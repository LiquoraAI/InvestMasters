"""Pydantic 输出模型（API 响应）。"""
from __future__ import annotations

from datetime import date as date_t
from typing import List, Optional

from pydantic import BaseModel


class AssetOut(BaseModel):
    code: str
    name: str
    asset_type: str
    sector: Optional[str] = None
    theme: Optional[str] = None
    is_hs300: int = 0


class OrderOut(BaseModel):
    agent_id: str
    trade_date: date_t
    code: str
    side: str
    shares: float
    price: float
    value: float
    cost: float
    reason: Optional[str] = None


class NavOut(BaseModel):
    agent_id: str
    trade_date: date_t
    cash: float
    holdings_value: float
    total_value: float
    daily_return: float
    cumulative_return: float
    turnover: float


class PositionOut(BaseModel):
    agent_id: str
    trade_date: date_t
    code: str
    shares: float
    price: float
    value: float
    weight: float


class DecisionOut(BaseModel):
    agent_id: str
    trade_date: date_t
    summary: str
    llm_text: Optional[str] = None
    n_buys: int
    n_sells: int
    cash_ratio: float


class AgentInfo(BaseModel):
    id: str
    name: str
    cn_name: str = ""
    style: str
    philosophy: str
    emoji: str
    color: str


class DashboardSummary(BaseModel):
    agents: List[AgentInfo]
    latest_date: Optional[date_t]
    nav: List[List]          # [[date, dalio, buffett, soros, wood], ...]
    holdings: dict            # agent_id -> [PositionOut]
    decisions: dict           # agent_id -> DecisionOut (latest)
    total_values: dict        # agent_id -> total_value
    cum_returns: dict         # agent_id -> cum_return
    daily_returns: dict       # agent_id -> latest daily_return
    names: dict = {}          # code -> 名称