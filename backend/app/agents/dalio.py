"""Ray Dalio — 全天候（All Weather）风险平价策略。

理念：跨"增长上行/增长下行/通胀上行/通胀下行"四场景均衡配置 **风险**，
权重 ∝ 1/波动率，主要持仓 ETF（权益/债券/黄金/商品），低换手、长期持有。
"""
from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd

from app.agents.base import AgentPlan, DecisionContext, StrategyAgent
from app.agents.indicators import ma, vol_annual
from app.data.universe import dalio_groups


GROUPS = {
    "equity": ("510300", "510500"),
    "bonds": ("511010",),
    "gold": ("518880",),
    "commodity": ("159980", "515220"),
}

# 备用长期权重（某 ETF 无波动率估计时）
GROUP_FALLBACK_WEIGHT = {"equity": 0.30, "bonds": 0.55, "gold": 0.075, "commodity": 0.075}
GROUP_MAX_WEIGHT = {"equity": 0.45, "bonds": 0.65, "gold": 0.15, "commodity": 0.15}

from app.config import MIN_CASH_RATIO  # noqa: E402


class DalioAgent(StrategyAgent):
    id = "dalio"
    name = "Ray Dalio"
    cn_name = "瑞·达里奥"
    style = "全天候风险平价"
    philosophy = "把风险、而不是资金，均衡地分散到增长与通胀的四种场景中。"
    emoji = "🦅"
    color = "#1f6f8b"

    def decide(self, ctx: DecisionContext) -> AgentPlan:
        # 月度再平衡节奏：距上次成交 < 21 天则持有
        if ctx.last_trade_date is not None:
            gap = (ctx.trade_date - ctx.last_trade_date).days
            if gap < 21:
                tv = max(1.0, ctx.portfolio.prev_total_value)
                hold = {c: (p.shares * (ctx.latest_close(c) or p.cost_basis)) / tv
                        for c, p in ctx.portfolio.positions.items()}
                return AgentPlan(target_weights=hold,
                                 summary="月度内的波动是常态而非信号，全天候组合按兵不动。")
        investable = 1.0 - MIN_CASH_RATIO
        group_vol: Dict[str, float] = {}
        n_codes: Dict[str, int] = {}
        for g, codes in GROUPS.items():
            vols = []
            for c in codes:
                df = ctx.prices.get(c)
                if df is None or len(df) < 60:
                    continue
                v = vol_annual(df["close"], 60)
                if v and v > 0:
                    vols.append(v)
            if not vols:
                pass
            else:
                group_vol[g] = float(np.mean(vols))
            n_codes[g] = max(1, len([c for c in codes if ctx.prices.get(c) is not None]))

        # 风险权重 ∝ 1/vol；缺失时用 GROUP_FALLBACK_WEIGHT
        raw = {}
        for g in GROUPS:
            v = group_vol.get(g)
            if v:
                raw[g] = 1.0 / v
            else:
                raw[g] = GROUP_FALLBACK_WEIGHT[g]

        # 约束成上限
        weights = self._cap(raw, investable)
        target: Dict[str, float] = {}
        reasoning = []
        for g, codes in GROUPS.items():
            wg = weights[g]
            # 组内等权
            usable = [c for c in codes if ctx.prices.get(c) is not None]
            if not usable:
                continue
            sub = wg / len(usable)
            for c in usable:
                target[c] = target.get(c, 0.0) + sub
            reasoning.append(f"{g}={wg:.1%}")

        summary = (
            f"今日按逆波动率维持风险平价：{', '.join(reasoning)}。"
            f"商品/债券/黄金/权益四象限风险均衡，仅在偏离阈值或月度触发时再平衡。持有不动即效率。"
        )
        return AgentPlan(target_weights=target, summary=summary,
                         reasons={c: "承担该场景风险" for c in target})

    @staticmethod
    def _cap(raw: Dict[str, float], investable: float) -> Dict[str, float]:
        total = sum(raw.values())
        w = {g: raw[g] / total * investable for g in raw}
        # 逐项压顶后重归一
        for _ in range(3):
            over = 0.0
            for g in w:
                if w[g] > GROUP_MAX_WEIGHT[g]:
                    over += w[g] - GROUP_MAX_WEIGHT[g]
                    w[g] = GROUP_MAX_WEIGHT[g]
            if over < 1e-4:
                break
            under = {g: w[g] for g in w if w[g] < GROUP_MAX_WEIGHT[g]}
            if sum(under.values()) > 0:
                for g in under:
                    w[g] += over * under[g] / sum(under.values())
            else:
                for g in w:
                    w[g] += over / len(w)
        return w