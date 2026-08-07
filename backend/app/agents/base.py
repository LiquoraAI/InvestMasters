"""Agent 基类与共享数据结构。

Agent 的接口很薄：输入 `DecisionContext`，输出 `AgentPlan`（目标权重表）。
订单生成、撮合、成本、风控、清仓都在 engine 统一处理，agent 只负责"想"。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import pandas as pd


def num(v) -> Optional[float]:
    """NaN 安全的数值转换：NaN/None/非法值 -> None。"""
    if v is None:
        return None
    try:
        f = float(v)
        return None if pd.isna(f) else f
    except (TypeError, ValueError):
        return None


@dataclass
class Position:
    code: str
    shares: float
    cost_basis: float   # 持仓均价


@dataclass
class PortfolioState:
    cash: float
    positions: Dict[str, Position]      # code -> Position
    prev_total_value: float             # 上一交易日总资产（用于参考）

    def market_value(self, prices: Dict[str, float]) -> float:
        return sum(p.shares * prices.get(p.code, p.cost_basis) for p in self.positions.values())

    def total_value(self, prices: Dict[str, float]) -> float:
        return self.cash + self.market_value(prices)


@dataclass
class AssetMeta:
    code: str
    name: str
    asset_type: str          # stock / etf
    sector: Optional[str]
    theme: Optional[str]
    dalio_group: Optional[str]


@dataclass
class DecisionContext:
    trade_date: pd.Timestamp
    universe: List[AssetMeta]
    prices: Dict[str, pd.DataFrame]        # code -> 历史日线含 date/open/high/low/close，已过滤 <= trade_date
    valuations: Dict[str, pd.DataFrame]   # code -> 估值序列含 date/pe/pb
    fundamentals: Dict[str, dict]         # code -> 最新可得基本面 dict（已按披露日对齐，无未来函数）
    portfolio: PortfolioState
    asset_index: Dict[str, AssetMeta]     # code -> meta（快速查找）
    last_trade_date: Optional[pd.Timestamp] = None   # 该 agent 最近一笔成交日（用于调仓节奏控制）

    def latest_close(self, code: str) -> Optional[float]:
        df = self.prices.get(code)
        if df is None or df.empty:
            return None
        return float(df["close"].iloc[-1])

    def close_as_of(self, code: str, date: pd.Timestamp) -> Optional[float]:
        df = self.prices.get(code)
        if df is None or df.empty:
            return None
        sub = df[df["date"] <= date]
        if sub.empty:
            return None
        return float(sub["close"].iloc[-1])

    def latest_pe(self, code: str, date: Optional[pd.Timestamp] = None) -> Optional[float]:
        df = self.valuations.get(code)
        if df is None or df.empty:
            return None
        d = date if date is not None else self.trade_date
        sub = df[df["date"] <= d]
        if sub.empty:
            return None
        return float(sub["pe"].iloc[-1]) if pd.notna(sub["pe"].iloc[-1]) else None


@dataclass
class AgentPlan:
    """目标权重表：code -> weight（0 表示清仓/不持有）。未列出的标的视为 0。
    引擎会据此生成买卖订单，留作现金的部分 = 1 - sum(weight)。
    """
    target_weights: Dict[str, float] = field(default_factory=dict)
    summary: str = ""              # 当日决策自述（大师口吻）
    reasons: Dict[str, str] = field(default_factory=dict)   # code -> 一句话理由


class StrategyAgent(ABC):
    id: str
    name: str
    cn_name: str = ""
    style: str
    philosophy: str
    emoji: str
    color: str

    @abstractmethod
    def decide(self, ctx: DecisionContext) -> AgentPlan:
        ...

    def meta(self) -> dict:
        return {
            "id": self.id, "name": self.name, "cn_name": self.cn_name, "style": self.style,
            "philosophy": self.philosophy, "emoji": self.emoji, "color": self.color,
        }