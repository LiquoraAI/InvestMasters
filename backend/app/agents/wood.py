"""Cathie Wood — ARK 颠覆性创新（Disruptive Innovation）策略。

理念：聚焦五大颠覆平台——人工智能、机器人、基因/基因组、区块链、新能源出行；
用 5 年时间视野押注指数级增长、容忍高估值与未盈利；高换手、高度集中。

落地：
1. 候选池：主题为 ai/semiconductor/ev/robotics/genomics/healthcare/growth_broad 的 ETF + 龙头股。
2. 成长信念分 = revenue_growth / profit_growth 排名 + 中期动量(120d) - 0.3*波动率；不强求 PE。
3. 取信念分前 ~10 名，权重 ∝ 信念分，单只 12% 上封，95% 部署（成长股需在火炉里有）。
4. 季度复盘节奏（每 63 交易日），非调度日保持目标，减少随机漂移换手。
"""
from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd

from app.agents.base import AgentPlan, DecisionContext, StrategyAgent, num
from app.agents.indicators import ret_ndays, vol_annual
from app.config import MAX_SINGLE_POSITION_RATIO, MIN_CASH_RATIO
from app.data.universe import CORE_STOCKS, CURATED_ETF, WOOD_THEMES

N_HOLD = 10
MAX_SINGLE_WOOD = 0.12
MIN_HISTORY = 120

THEME_PASS = set(WOOD_THEMES)   # ai/semiconductor/ev/robotics/genomics/healthcare/growth_broad


class WoodAgent(StrategyAgent):
    id = "wood"
    name = "Cathie Wood"
    cn_name = "凯茜·伍德"
    style = "颠覆性创新"
    philosophy = "我们押注科学的指数级进步：AI、机器人、基因组、区块链、新能源出行被市场系统性低估。"
    emoji = "🦄"
    color = "#7e22ce"

    def decide(self, ctx: DecisionContext) -> AgentPlan:
        # 季度调仓节奏：距上次成交 < 63 天则持有
        if ctx.last_trade_date is not None:
            gap = (ctx.trade_date - ctx.last_trade_date).days
            if gap < 63:
                return AgentPlan(
                    target_weights=self._keep_current(ctx),
                    summary="季度内的噪音不改变指数级成长的判断。持有，让颠覆性技术自己证明自己。",
                )
        rows = []
        for a in ctx.universe:
            theme = a.theme
            if theme not in THEME_PASS:
                continue
            df = ctx.prices.get(a.code)
            if df is None or len(df) < MIN_HISTORY:
                continue
            close = df["close"]
            m120 = ret_ndays(close, 120)
            m60 = ret_ndays(close, 60)
            v = vol_annual(close, 60)
            if v is None or v <= 0 or m60 is None:
                continue
            fin = ctx.fundamentals.get(a.code) or {}
            rev = num(fin.get("revenue_growth"))
            pg = num(fin.get("profit_growth"))
            # 成长信念分（ETF 没有财务时退化为纯动量分）
            if rev is not None and pg is not None:
                growth = (np.tanh(rev / 100.0) * 0.5 + np.tanh(pg / 100.0) * 0.3)
            else:
                growth = 0.5
            belief = (
                0.5 *growth
                + 0.30 * np.tanh(max(m120 or 0, 0) * 6)
                + 0.10 * np.tanh(max(m60 or 0, 0) * 10)
                - 0.10 * np.tanh((v - 0.25) * 6)
            )
            belief = float(np.clip(belief, 0, 1))
            if belief <= 0:
                continue
            rows.append({"code": a.code, "name": a.name, "belief": belief, "theme": theme, "m120": m120})

        if not rows:
            summary = "颠覆平台暂无可靠成长证据；保留仓位，等待指数级增长被验证。耐心是创新投资的第一原则。"
            return AgentPlan(target_weights=self._keep_current(ctx), summary=summary)

        df = pd.DataFrame(rows).sort_values("belief", ascending=False).reset_index(drop=True)
        chosen = df.head(N_HOLD).copy()
        invested = 1.0 - MIN_CASH_RATIO - 0.03   # 留三分额外现金缓冲成长波动
        raw = chosen["belief"].values
        tot = raw.sum()
        target: Dict[str, float] = {}
        for w_b, (_, r) in zip(raw, chosen.iterrows()):
            w = float(min(MAX_SINGLE_WOOD, (w_b / tot) * invested))
            target[r["code"]] = w
        # 若所有上封后剩余资金未用，自然落为现金（可接受，体现"逼空就先不追"）

        names = ", ".join(f"{r['name']}({r['theme']})" for _, r in chosen.iterrows())
        summary = (
            f"五大颠覆平台中筛出 {len(target)} 只指数级成长候选：{names}。"
            f"权重随成长信念分布，单只上封 12%，留约 5% 现金枕刀——波动是创新投资的朋友而非敌人。"
        )
        return AgentPlan(target_weights=target, summary=summary,
                         reasons={c: "颠覆平台指数级成长" for c in target})

    @staticmethod
    def _keep_current(ctx: DecisionContext) -> Dict[str, float]:
        tv = max(1.0, ctx.portfolio.prev_total_value)
        out: Dict[str, float] = {}
        for c, pos in ctx.portfolio.positions.items():
            p = ctx.latest_close(c) or pos.cost_basis
            out[c] = (pos.shares * p) / tv
        return out