"""回测 / 每日运行引擎。

流程：
1. 装载 universe（个股 + ETF）并幂等落库 Asset 表。
2. 预取所有价格/估值/基本面（akshare 本地 parquet 缓存，重跑不重复请求）。
3. 以 510300 的交易日为日历，逐日：
   - 截断行情/估值到当日 -> 组装共享 market dict
   - 每 agent 基于其 portfolio 与共享 market 构建 DecisionContext -> decide()
   - 引擎将目标权重翻译成 100 股取整的订单，先卖后买、控成本/现金/单票上限
   - 落库 Order / PositionSnapshot / NavSnapshot / Decision
"""
from __future__ import annotations

import logging
import time
from datetime import date as date_t
from typing import Dict, List, Optional

import pandas as pd
from tqdm import tqdm

from app.agents.base import AgentPlan, AssetMeta, DecisionContext, PortfolioState, Position, StrategyAgent
from app.config import (
    COMMISSION,
    INITIAL_CAPITAL,
    MAX_SINGLE_POSITION_RATIO,
    MIN_CASH_RATIO,
    NO_TRADE_BAND,
)
from app.data import akshare_client as akc
from app.data.universe import get_full_universe
from app.db import get_session, init_db
from app.engine.portfolio_utils import to_lot, trade_cost, trading_dates_from
from app.models import Asset, Decision, NavSnapshot, Order, PositionSnapshot

log = logging.getLogger("invesmaster.engine")


class BacktestEngine:
    def __init__(self, agents: List[StrategyAgent]) -> None:
        self.agents = {a.id: a for a in agents}
        self.universe_meta: Dict[str, AssetMeta] = {}
        self.prices_full: Dict[str, pd.DataFrame] = {}
        self.vals_full: Dict[str, pd.DataFrame] = {}
        self.fundamentals: Dict[str, pd.DataFrame] = {}

    # --------------------------------------------------------------
    # 数据装载
    # --------------------------------------------------------------
    def load_universe_and_data(self, fetch_start: str, end: str, with_fundamentals: bool = True) -> None:
        uni = get_full_universe()
        self.universe_meta = {
            r["code"]: AssetMeta(code=r["code"], name=r["name"], asset_type=r["asset_type"],
                                  sector=r["sector"], theme=r["theme"], dalio_group=r["dalio_group"])
            for _, r in uni.iterrows()
        }
        # 幂等落库 assets
        with get_session() as db:
            for a in self.universe_meta.values():
                row = db.get(Asset, a.code)
                if row is None:
                    row = Asset(code=a.code, name=a.name, asset_type=a.asset_type,
                                sector=a.sector, theme=a.theme, is_hs300=0)
                    db.add(row)
                else:
                    row.name = a.name; row.asset_type = a.asset_type
                    row.sector = a.sector; row.theme = a.theme
            db.commit()

        log.info("加载行情 %d 只标的 ...", len(self.universe_meta))
        for code, meta in tqdm(self.universe_meta.items(), desc="daily prices"):
            df = akc.fetch_daily(code, fetch_start, end, is_etf=(meta.asset_type == "etf"))
            if df is not None and not df.empty:
                self.prices_full[code] = df

        if with_fundamentals:
            log.info("加载估值与基本面 ...")
            for code, meta in tqdm(self.universe_meta.items(), desc="fundamentals"):
                if meta.asset_type != "stock":
                    continue
                val = akc.fetch_valuation(code)
                if val is not None and not val.empty:
                    self.vals_full[code] = val
                fin = akc.fetch_financial(code)
                if fin is not None and not fin.empty:
                    self.fundamentals[code] = fin

    # --------------------------------------------------------------
    # 状态初始化 / 恢复
    # --------------------------------------------------------------
    def _seed_portfolios(self, start: str) -> Dict[str, PortfolioState]:
        """从库中最近一期持仓快照恢复；否则给 fresh 现金组合。"""
        out: Dict[str, PortfolioState] = {}
        s = pd.to_datetime(start).date()
        with get_session() as db:
            for aid in self.agents:
                latest = (db.query(NavSnapshot)
                            .filter(NavSnapshot.agent_id == aid, NavSnapshot.trade_date < s)
                            .order_by(NavSnapshot.trade_date.desc()).first())
                if latest is None:
                    out[aid] = PortfolioState(cash=INITIAL_CAPITAL, positions={},
                                              prev_total_value=INITIAL_CAPITAL)
                    continue
                poss = (db.query(PositionSnapshot)
                          .filter(PositionSnapshot.agent_id == aid,
                                  PositionSnapshot.trade_date == latest.trade_date)
                          .all())
                pos_dict = {}
                for p in poss:
                    pos_dict[p.code] = Position(code=p.code, shares=p.shares,
                                                cost_basis=float(p.value / max(p.shares, 1)))
                out[aid] = PortfolioState(cash=latest.cash, positions=pos_dict,
                                          prev_total_value=latest.total_value)
        return out

    # --------------------------------------------------------------
    # 单步执行
    # --------------------------------------------------------------
    def _price_on(self, code: str, d: pd.Timestamp, trunc: Optional[pd.DataFrame] = None) -> Optional[float]:
        df = trunc if trunc is not None else self.prices_full.get(code)
        if df is None or df.empty:
            return None
        sub = df[df["date"] <= d]
        if sub.empty:
            return None
        return float(sub["close"].iloc[-1])

    def _execute(self, aid: str, plan: AgentPlan, portfolio: PortfolioState, d: pd.Timestamp,
                 prices_today: Dict[str, float], day: date_t) -> Dict:
        """把目标权重翻译成订单并更新 portfolio。返回 {'orders':[..], 'turnover': x}。"""
        total_value = portfolio.cash + sum(p.shares * (prices_today.get(p.code) or p.cost_basis)
                                          for p in portfolio.positions.values())
        prev_value = portfolio.prev_total_value or total_value

        # 目标市值（压单票上限）
        target_weights = dict(plan.target_weights or {})
        for c in list(target_weights):
            target_weights[c] = min(max(target_weights[c], 0.0), MAX_SINGLE_POSITION_RATIO)
        # 不超用现金
        invested_cap = 1.0 - MIN_CASH_RATIO
        if sum(target_weights.values()) > invested_cap:
            scale = invested_cap / sum(target_weights.values())
            target_weights = {c: w * scale for c, w in target_weights.items()}

        orders: List[dict] = []
        positions = portfolio.positions

        # 先卖
        sell_turn = 0.0
        band = NO_TRADE_BAND * total_value
        for code in list(positions.keys()):
            cur = positions[code]
            price = prices_today.get(code)
            if price is None or price <= 0:
                continue   # 今日不可交易（停牌等）
            desired_w = target_weights.get(code, 0.0)
            desired_shares = to_lot(desired_w * total_value / price, "floor")
            sell_sh = cur.shares - desired_shares
            if sell_sh <= 0:
                continue
            if desired_shares > 0 and sell_sh * price < band:
                continue   # 带宽内微调不动
            value = sell_sh * price
            cost = trade_cost(value, "sell")
            if cost >= value:
                continue
            portfolio.cash += value - cost
            sell_turn += value
            cur.shares = desired_shares
            orders.append({"side": "sell", "code": code, "shares": sell_sh,
                           "price": price, "value": value, "cost": cost})
            if cur.shares <= 0:
                del positions[code]

        # 再考虑补卖被之前持有但仓位仍在 target_weights 内的 code（已处理）
        # 再执行买入
        buy_turn = 0.0
        max_spendable = max(0.0, portfolio.cash - MIN_CASH_RATIO * total_value)
        # 以目标权重降序排序，确保大头先配
        for code, w in sorted(target_weights.items(), key=lambda kv: -kv[1]):
            price = prices_today.get(code)
            if price is None or price <= 0:
                continue
            cur_sh = positions.get(code).shares if code in positions else 0.0
            desired = to_lot(w * total_value / price, "floor")
            need = desired - cur_sh
            if need <= 0:
                continue
            if need * price < band:
                continue   # 带宽内微调不动
            need = to_lot(need, "floor")
            if need <= 0:
                continue
            value = need * price
            cost = trade_cost(value, "buy")
            if value + cost > max_spendable:
                # 缩手
                adj = (max_spendable) / (price * (1 + COMMISSION))
                adj_lot = to_lot(adj, "floor")
                if adj_lot < 100:
                    continue
                need = adj_lot
                value = need * price
                cost = trade_cost(value, "buy")
                if value + cost > max_spendable:
                    continue
            if code not in positions:
                positions[code] = Position(code=code, shares=0.0, cost_basis=price)
            pos = positions[code]
            pos.cost_basis = (pos.cost_basis * pos.shares + price * need) / max(pos.shares + need, 1)
            pos.shares += need
            portfolio.cash -= value + cost
            max_spendable -= value + cost
            buy_turn += value
            orders.append({"side": "buy", "code": code, "shares": need,
                           "price": price, "value": value, "cost": cost})

        turnover = (sell_turn + buy_turn) / max(total_value, 1)
        return {"orders": orders, "turnover": turnover, "total_value": total_value, "prev_value": prev_value}

    # --------------------------------------------------------------
    # 主循环
    # --------------------------------------------------------------
    def run(self, start: str, end: str, with_fundamentals: bool = True, llm: bool = False) -> Dict[str, list]:
        init_db()
        # 需要历史缓冲，至少 +200 交易日
        fetch_start = (pd.to_datetime(start) - pd.Timedelta(days=365)).strftime("%Y%m%d")
        end_fmt = pd.to_datetime(end).strftime("%Y%m%d")
        self.load_universe_and_data(fetch_start, end_fmt, with_fundamentals=with_fundamentals)

        dates = trading_dates_from(self.prices_full, start, end)
        if not dates:
            raise RuntimeError("无可用交易日（行情未拉取成功）")
        log.info("共 %d 个交易日 [%s ~ %s]", len(dates), dates[0], dates[-1])

        # ---- 提速 1：收盘价转置为 日期×标的 矩阵，每日一次矩阵切片 ----
        close_mat = pd.DataFrame(
            {c: df.set_index("date")["close"] for c, df in self.prices_full.items()}
        ).sort_index()
        mat_index = close_mat.index

        # ---- 提速 2：财务按披露日预排序，二分定位 ----
        import numpy as np
        fin_idx = {}
        for c, df in self.fundamentals.items():
            df2 = df.sort_values("available_date")
            fin_idx[c] = (df2["available_date"].values, df2.reset_index(drop=True))

        portfolios = self._seed_portfolios(start)
        # 每 agent 最后交易日（用于调仓节奏），先从库中恢复
        last_trade: Dict[str, Optional[pd.Timestamp]] = {}
        with get_session() as db:
            for aid in self.agents:
                d = (db.query(Order.trade_date)
                      .filter(Order.agent_id == aid)
                      .order_by(Order.trade_date.desc()).first())
                last_trade[aid] = pd.Timestamp(d[0]) if d else None
        results: Dict[str, list] = {aid: [] for aid in self.agents}
        # 昨日总资产（日收益基准），初始为种子组合市值
        prev_tv: Dict[str, float] = {aid: portfolios[aid].prev_total_value for aid in self.agents}

        for d in dates:
            ts = pd.Timestamp(d)
            day = d
            # ---- 矩阵切片：截到最后 260 行（覆盖 120 日动量 + 波动） ----
            loc = mat_index.searchsorted(ts, side="right")
            sub_mat = close_mat.iloc[max(0, loc - 260):loc]
            trunc_prices: Dict[str, pd.DataFrame] = {}
            prices_today: Dict[str, float] = {}
            for code in sub_mat.columns:
                s = sub_mat[code].dropna()
                if len(s) < 2:
                    continue
                trunc_prices[code] = pd.DataFrame({"date": s.index, "close": s.values})
                if s.index[-1].date() == day:
                    prices_today[code] = float(s.iloc[-1])
            # 估值：全量传入，latest_pe 内部已按 as-of 过滤
            trunc_vals = self.vals_full
            # 财务：二分定位最新可得披露
            fund_today: Dict[str, dict] = {}
            for c, (avail, df2) in fin_idx.items():
                i = np.searchsorted(avail, np.datetime64(ts), "right")
                if i > 0:
                    fund_today[c] = df2.iloc[i - 1].to_dict()

            # 沪深300ETF 当日涨跌（市场背景，供 LLM 点评使用）
            hs300_chg = None
            if "510300" in close_mat.columns:
                s300 = close_mat["510300"].dropna().iloc[max(0, loc - 2):loc]
                if len(s300) >= 2:
                    hs300_chg = float(s300.iloc[-1] / s300.iloc[-2] - 1)

            # ---- 提速 3：四个 agent 的数据合并，每天只提交一次 ----
            pending: list = []
            for aid, agent in self.agents.items():
                portfolio = portfolios[aid]
                prev_total = portfolio.cash + sum(p.shares * (prices_today.get(p.code) or p.cost_basis)
                                                 for p in portfolio.positions.values())
                portfolio.prev_total_value = prev_total

                ctx = DecisionContext(
                    trade_date=ts,
                    universe=list(self.universe_meta.values()),
                    prices=trunc_prices,
                    valuations=trunc_vals,
                    fundamentals=fund_today,
                    portfolio=portfolio,
                    asset_index=self.universe_meta,
                    last_trade_date=last_trade.get(aid),
                )
                plan = agent.decide(ctx)
                exec_out = self._execute(aid, plan, portfolio, ts, prices_today, day)
                exec_out["plan_summary"] = plan.summary or ""
                if exec_out["orders"]:
                    last_trade[aid] = ts
                    for o in exec_out["orders"]:
                        pending.append(Order(agent_id=aid, trade_date=day, code=o["code"],
                                             side=o["side"], shares=o["shares"], price=o["price"],
                                             value=o["value"], cost=o["cost"],
                                             reason=plan.reasons.get(o["code"])))

                # 当日 NAV 快照（日收益 = 今日总资产 / 昨日总资产 - 1）
                cash = portfolio.cash
                mv = sum(p.shares * (prices_today.get(p.code) or p.cost_basis) for p in portfolio.positions.values())
                tv = cash + mv
                prev_day_tv = prev_tv.get(aid) or tv
                daily_ret = (tv / prev_day_tv - 1.0) if prev_day_tv > 0 else 0.0
                prev_tv[aid] = tv

                n_buys = sum(1 for o in exec_out["orders"] if o["side"] == "buy")
                n_sells = sum(1 for o in exec_out["orders"] if o["side"] == "sell")

                # LLM 大师口吻点评（优先复用当日已有；每日模式且配置 key 时新生成）
                llm_text = self._llm_commentary(
                    agent, day, tv, daily_ret, portfolio, exec_out, prices_today, hs300_chg,
                    allow_generate=llm)

                pending.append(NavSnapshot(agent_id=aid, trade_date=day, cash=cash,
                                           holdings_value=mv, total_value=tv,
                                           daily_return=daily_ret, cumulative_return=0.0,
                                           turnover=exec_out["turnover"]))
                for code, p in portfolio.positions.items():
                    px = prices_today.get(code) or p.cost_basis
                    pending.append(PositionSnapshot(agent_id=aid, trade_date=day, code=code,
                                                    shares=p.shares, price=px,
                                                    value=p.shares * px,
                                                    weight=(p.shares * px) / max(tv, 1)))
                pending.append(Decision(agent_id=aid, trade_date=day,
                                        summary=plan.summary or "",
                                        llm_text=llm_text,
                                        n_buys=n_buys, n_sells=n_sells,
                                        cash_ratio=cash / max(tv, 1)))
                results[aid].append({"date": day, "total_value": tv, "daily_return": daily_ret})

            with get_session() as db:
                # 幂等：重复跑同一天时先清掉当日旧行（cron 节假日重跑安全）
                for m in (Order, PositionSnapshot, NavSnapshot, Decision):
                    db.query(m).filter(m.trade_date == day).delete(
                        synchronize_session=False)
                db.add_all(pending)
                db.commit()

        # 回填累计收益
        self._backfill_cumulative()
        return results

    def _llm_commentary(self, agent: StrategyAgent, day: date_t, tv: float, daily_ret: float,
                        portfolio: PortfolioState, exec_out: Dict,
                        prices_today: Dict[str, float], hs300_chg: Optional[float],
                        allow_generate: bool = True) -> Optional[str]:
        """组装当日上下文并调用 LLM 生成大师口吻点评。
        无论何种模式都先复用当日已有点评（幂等重跑不丢反省、不重复调用）。"""
        from app import llm as llm_mod
        with get_session() as db:
            existing = (db.query(Decision)
                        .filter(Decision.agent_id == agent.id, Decision.trade_date == day)
                        .first())
            if existing is not None and existing.llm_text:
                return existing.llm_text
        if not allow_generate or not llm_mod.is_configured():
            return None
        # 实时市场快讯（Tavily），让点评"keep updated"
        news_block = ""
        try:
            from app import news as news_mod
            news = news_mod.search_news(f"{day} A股市场 收盘 行情 要闻", max_results=3)
            news_block = news_mod.format_news_block(news)
        except Exception:
            pass
        name_of = lambda c: self.universe_meta[c].name if c in self.universe_meta else c
        orders = [{"side": o["side"], "name": name_of(o["code"]),
                   "shares": o["shares"], "price": o["price"], "value": o["value"]}
                  for o in exec_out["orders"]]
        holds = sorted(
            ({"name": name_of(c), "weight": (p.shares * (prices_today.get(c) or p.cost_basis)) / max(tv, 1)}
             for c, p in portfolio.positions.items()),
            key=lambda h: -h["weight"])
        # 取当日决策摘要（素材）——由调用方 plan 提供，此处从 exec_out 无法拿到，简化为 None 时跳过
        return llm_mod.generate_commentary(agent.id, agent.name, {
            "date": str(day),
            "total_value": tv,
            "daily_return": daily_ret,
            "cum_return": tv / INITIAL_CAPITAL - 1,
            "cash_ratio": portfolio.cash / max(tv, 1),
            "hs300_chg": hs300_chg,
            "orders": orders,
            "holdings": holds,
            "rule_summary": exec_out.get("plan_summary"),
            "news_block": news_block,
        })

    def _backfill_cumulative(self) -> None:
        with get_session() as db:
            for aid in self.agents:
                rows = (db.query(NavSnapshot).filter(NavSnapshot.agent_id == aid)
                        .order_by(NavSnapshot.trade_date).all())
                if not rows:
                    continue
                base = rows[0].total_value / (1 + (rows[0].daily_return or 0.0)) or rows[0].total_value
                for r in rows:
                    r.cumulative_return = r.total_value / base - 1.0
            db.commit()


# -------------------------------------------------------------------- #
# Agent 工厂
# -------------------------------------------------------------------- #
def default_agents() -> List[StrategyAgent]:
    from app.agents.dalio import DalioAgent
    from app.agents.buffett import BuffettAgent
    from app.agents.soros import SorosAgent
    from app.agents.wood import WoodAgent
    return [DalioAgent(), BuffettAgent(), SorosAgent(), WoodAgent()]