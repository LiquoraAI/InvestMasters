"""Warren Buffett — 质量价值（Quality + Value）策略。

理念：以合理价买入优秀公司 -> 长期持有、集中下注、极少换手。
筛选标准：高 ROE / 高毛利率 / 低负债 / 低且合理的 PE；分红再投资不操作。
策略上：质量×价值综合分排名选 ~8 只集中持有，设置换仓滞后（hysteresis）抑制抖动。
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

from app.agents.base import AgentPlan, AssetMeta, DecisionContext, StrategyAgent, num
from app.agents.indicators import vol_annual
from app.config import MAX_SINGLE_POSITION_RATIO, MIN_CASH_RATIO

N_HOLD = 8
MIN_ROE = 12.0
MIN_GROSS_MARGIN = 25.0
MIN_EQUITY_RATIO = 25.0
PE_BAND = (3.0, 25.0)
HYSTERESIS_RANK = 12            # 持仓须保持在前12名，避免反复进出


class BuffettAgent(StrategyAgent):
    id = "buffett"
    name = "Warren Buffett"
    cn_name = "沃伦·巴菲特"
    style = "质量价值"
    philosophy = "以合理的价格买入伟大的公司，然后耐心持有。市场短期是投票机，长期是称重机。"
    emoji = "🐡"
    color = "#b45309"

    def decide(self, ctx: DecisionContext) -> AgentPlan:
        # 月度调仓节奏：距离上次成交 < 21 天则坚定持有（但硬门槛失效时强制重审）
        if ctx.last_trade_date is not None:
            gap = (ctx.trade_date - ctx.last_trade_date).days
            if gap < 21 and not self._hard_gate_broken(ctx):
                return AgentPlan(
                    target_weights=self._keep_current(ctx),
                    summary="今日不动。伟大公司不需要每天重新审视——耐心和纪律就是阿尔法。",
                )
        rows = []
        for a in ctx.universe:
            if a.asset_type != "stock":
                continue
            fin = ctx.fundamentals.get(a.code, {}) or {}
            roe = num(fin.get("roe_ann")) or num(fin.get("roe"))
            gm = num(fin.get("gross_margin")) or num(fin.get("op_margin"))
            er = num(fin.get("equity_ratio"))
            pg = num(fin.get("profit_growth"))
            pe = ctx.latest_pe(a.code)

            if roe is None or gm is None or er is None:
                continue
            if roe < MIN_ROE or gm < MIN_GROSS_MARGIN or er < MIN_EQUITY_RATIO:
                continue
            if pe is None or not (PE_BAND[0] <= pe <= PE_BAND[1]):
                if pe is not None and (pe <= PE_BAND[0] or pe > PE_BAND[1]):
                    continue
            last_price = ctx.latest_close(a.code)
            if last_price is None or last_price <= 0:
                continue
            rows.append({
                "code": a.code, "name": a.name, "roe": roe, "gm": gm, "er": er,
                "pe": pe if pe else 20.0, "pg": pg if pg is not None else 0.0,
                "price": last_price,
            })

        if not rows:
            # 没有合格标的 -> 持有不动（保留当前仓位）
            summary = "今日无新增合格标的。质量门槛未松，宁可持仓不动也不勉强。"
            return AgentPlan(target_weights=self._keep_current(ctx), summary=summary)

        df = pd.DataFrame(rows)
        # 归一排名（0..1，越大越优）
        df["roe_r"] = df["roe"].rank(pct=True)
        df["gm_r"] = df["gm"].rank(pct=True)
        df["pg_r"] = df["pg"].rank(pct=True)
        df["pe_r"] = (-df["pe"]).rank(pct=True)             # 低 PE 更优
        df["score"] = 0.40 * df["roe_r"] + 0.20 * df["gm_r"] + 0.15 * df["pg_r"] + 0.25 * df["pe_r"]
        df = df.sort_values("score", ascending=False).reset_index(drop=True)

        top = df.head(N_HOLD)
        held_codes = set(ctx.portfolio.positions.keys())

        # 迟滞：保留仍然在前 HYSTERESIS_RANK 内的持仓，避免短期排名抖动
        survivors = df.head(HYSTERESIS_RANK)["code"].tolist()
        keep_held = [c for c in held_codes if c in survivors and c in set(df["code"])]
        # 合成新持仓集合：优先保留已持有且仍合格者，再用 top 补齐
        chosen = []
        for c in top["code"].tolist():
            chosen.append(c)
        for c in keep_held:
            if c not in chosen:
                chosen.append(c)
        chosen = chosen[:N_HOLD]
        if not chosen:
            summary = "已持仓公司质量仍优，长期持有的耐心是一等一的投资纪律。"
            return AgentPlan(target_weights=self._keep_current(ctx), summary=summary)

        investable = 1.0 - MIN_CASH_RATIO
        w = min(1.0 / len(chosen), MAX_SINGLE_POSITION_RATIO)
        # 资金分配：相等权（受单只 15% 上限约束）；若有余额留给现金
        total_w = min(investable, w * len(chosen))
        per = total_w / len(chosen)
        target: Dict[str, float] = {c: per for c in chosen}

        # 摘要
        picks = ", ".join(f"{r['name']}({r['pe']:.1f}x/ROE{r['roe']:.1f}%)" for _, r in df[df["code"].isin(chosen)].iterrows())
        summary = (
            f"质量+价值双维度筛出 {len(chosen)} 家伟大公司：{picks}。"
            f"换手压制：保留仍排在前 {HYSTERESIS_RANK} 名的持仓，集中下注后长期持有，避免被市场情绪裹挟。"
        )
        reasons = {c: "高ROE+低估值+低负债的护城河公司，长期持有" for c in target}
        return AgentPlan(target_weights=target, summary=summary, reasons=reasons)

    @staticmethod
    def _hard_gate_broken(ctx: DecisionContext) -> bool:
        """任一持仓的硬性质量门槛失效（ROE/毛利率/负债），强制重审。"""
        for c in ctx.portfolio.positions:
            fin = ctx.fundamentals.get(c, {}) or {}
            roe = num(fin.get("roe_ann")) or num(fin.get("roe"))
            gm = num(fin.get("gross_margin")) or num(fin.get("op_margin"))
            er = num(fin.get("equity_ratio"))
            if roe is not None and gm is not None and er is not None:
                if roe < MIN_ROE or gm < MIN_GROSS_MARGIN or er < MIN_EQUITY_RATIO:
                    return True
        return False

    @staticmethod
    def _keep_current(ctx: DecisionContext) -> Dict[str, float]:
        tv = max(1.0, ctx.portfolio.prev_total_value)
        out: Dict[str, float] = {}
        for c, pos in ctx.portfolio.positions.items():
            p = ctx.latest_close(c) or pos.cost_basis
            out[c] = (pos.shares * p) / tv
        return out