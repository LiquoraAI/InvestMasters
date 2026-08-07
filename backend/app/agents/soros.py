"""George Soros — 反身性（Reflexivity）/ 动量择时策略。

理念：市场认知与基本面互相强化形成 feedback loop，趋势会自我实现；
高信念非对称下注赚趋势，趋势被证伪时快速止损。

落地：
1. 全市场扫可交易标的（含 ETF），用 trend_score + 60日动量 + RSI 状态构造信念分。
2. 用 510300（沪深300ETF）作为市场 regime：若跌破 60 日均线 -> 防御，仓位大幅压低。
3. 按信念分 ∝ score / vol 做风险预算分配，取前 ~6 名，单只上封；负信念不持仓。
4. 每日可决策（择时型，换手较高），但 100 股取整与 5% 漂移阈值天然抑制微动。
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

from app.agents.base import AgentPlan, DecisionContext, StrategyAgent
from app.agents.indicators import ma, ret_ndays, rsi, trend_score, vol_annual
from app.config import MAX_SINGLE_POSITION_RATIO, MIN_CASH_RATIO

N_HOLD = 6
REGIME_CODE = "510300"
MIN_HISTORY = 80
SCORE_THRESHOLD = 0.25
PASS_MOM = 0.03


class SorosAgent(StrategyAgent):
    id = "soros"
    name = "George Soros"
    cn_name = "乔治·索罗斯"
    style = "反身性动量择时"
    philosophy = "不确定中下注趋势的真实性，确认错误要比确认正确更重要。认知会改变现实，现实再反作用于认知。"
    emoji = "🦊"
    color = "#7c2d12"

    def decide(self, ctx: DecisionContext) -> AgentPlan:
        # 市场 regime（沪深300etf vs MA60 + 是否负动量）
        regime_str = "正常"
        max_equity = MAX_SINGLE_POSITION_RATIO
        regime_dial = 1.0
        rp = ctx.prices.get(REGIME_CODE)
        if rp is not None and not rp.empty:
            close = rp["close"]
            last = float(close.iloc[-1])
            ma60 = ma(close, 60)
            m60 = ret_ndays(close, 60)
            if ma60 is not None and last < ma60:
                regime_str = "防御"
                regime_dial = 0.40
            elif m60 is not None and m60 < -0.05:
                regime_str = "谨慎"
                regime_dial = 0.70

        rows = []
        for a in ctx.universe:
            df = ctx.prices.get(a.code)
            if df is None or len(df) < MIN_HISTORY:
                continue
            close = df["close"]
            ts = trend_score(close)
            m60 = ret_ndays(close, 60)
            m20 = ret_ndays(close, 20)
            r = rsi(close, 14)
            v = vol_annual(close, 60)
            if ts is None or m60 is None or v is None or v <= 0:
                continue
            if ts < SCORE_THRESHOLD or m60 < PASS_MOM:
                continue
            if r is not None and r > 85:
                continue   # 极度超买暂避
            # 信念分：趋势强度 * (动量) ^0.5
            belief = (0.6 * ts + 0.25 * np.tanh(m60 * 5) + 0.15 * np.tanh(m20 * 10))
            belief = float(np.clip(belief, 0, 1))
            rows.append({"code": a.code, "name": a.name, "belief": belief, "vol": v, "ts": ts})

        if not rows:
            summary = (
                f"市场 regime={regime_str}：未识别到上行反身性机会，且趋势反馈未成立。"
                f"原则——看不懂就不动，本金未被消耗即已胜出。当前以现金与既有持仓为主。"
            )
            return AgentPlan(target_weights=self._keep_current_low(ctx, 0.5),
                             summary=summary)

        df = pd.DataFrame(rows)
        # 风险预算：weight ∝ belief / vol
        df["rw"] = (df["belief"] / df["vol"]).clip(lower=0)
        alive = df[df["belief"] > 0]["code"].tolist()   # 截断前记录趋势未破全集
        df = df.sort_values("rw", ascending=False).head(N_HOLD).reset_index(drop=True)
        invested_max = (1.0 - MIN_CASH_RATIO) * regime_dial
        raw = df["rw"].values
        tot = raw.sum()
        weights = []
        for rw, (_, r) in zip(raw, df.iterrows()):
            w = rw / tot * invested_max
            w = float(min(w, max_equity))
            weights.append(w)
        # 单只上封后剩余留给现金（不强行用满）
        target: Dict[str, float] = {}
        for w, (_, r) in zip(weights, df.iterrows()):
            target[r["code"]] = w

        # 退出迟滞：已持仓但掉出前 N、而趋势未破（belief>0）者继续持有，避免反复进出
        new_codes = set(target)
        tv = max(1.0, ctx.portfolio.prev_total_value)
        for c, pos in ctx.portfolio.positions.items():
            if c in new_codes or c not in alive:
                continue
            px = ctx.latest_close(c) or pos.cost_basis
            cur_w = (pos.shares * px) / tv
            target[c] = min(cur_w, max_equity)

        names = ", ".join(f"{r['name']}({r['ts']:.2f})" for _, r in df.iterrows())
        summary = (
            f"市场 regime={regime_str}（{REGIME_CODE} vs MA60）。"
            f"反身性线索集中在 {len(target)} 只：{names}。"
            f"按信念×1/波动率做风险预算、单只封顶 {max_equity:.0%}；证伪迹象一旦出现立即止损减仓。"
        )
        return AgentPlan(target_weights=target, summary=summary,
                         reasons={c: "趋势反馈成立+风险预算" for c in target})

    @staticmethod
    def _keep_current_low(ctx: DecisionContext, scale: float) -> Dict[str, float]:
        """防御模式下：维持持仓但下调目标权重以触发减仓。"""
        tv = max(1.0, ctx.portfolio.prev_total_value)
        out: Dict[str, float] = {}
        for c, pos in ctx.portfolio.positions.items():
            p = ctx.latest_close(c) or pos.cost_basis
            out[c] = (pos.shares * p) / tv * scale
        return out