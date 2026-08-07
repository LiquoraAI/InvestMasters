"""持久化模型：资产元数据、订单、每日快照、决策记录。"""
from __future__ import annotations

from datetime import date as date_t

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.db import Base


class Asset(Base):
    """交易标的元数据。"""
    __tablename__ = "assets"

    code = Column(String(16), primary_key=True)          # 600519 / 510300
    name = Column(String(64), nullable=False)
    asset_type = Column(String(16), nullable=False)        # stock / etf
    sector = Column(String(64), nullable=True)             # 行业 / ETF 分类
    theme = Column(String(32), nullable=True)              # Wood 主题: ev/genomics/ai/...
    is_hs300 = Column(Integer, default=0)                 # 是否沪深300成分

    __table_args__ = (Index("ix_assets_type", "asset_type"),)


class Order(Base):
    """每笔成交订单（模拟在当日收盘价撮合）。"""
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_id = Column(String(32), nullable=False, index=True)
    trade_date = Column(Date, nullable=False, index=True)
    code = Column(String(16), ForeignKey("assets.code"), nullable=False)
    side = Column(String(4), nullable=False)               # buy / sell
    shares = Column(Float, nullable=False)                 # A 股 100 股整数，卖出可为 0
    price = Column(Float, nullable=False)
    value = Column(Float, nullable=False)                  # 不含成本
    cost = Column(Float, nullable=False, default=0.0)     # 佣金+印花税
    reason = Column(String(255), nullable=True)

    __table_args__ = (Index("ix_orders_agent_date", "agent_id", "trade_date"),)


class NavSnapshot(Base):
    """每日 NAV 快照（每 agent 每日一行）。"""
    __tablename__ = "nav_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_id = Column(String(32), nullable=False)
    trade_date = Column(Date, nullable=False)
    cash = Column(Float, nullable=False)
    holdings_value = Column(Float, nullable=False)
    total_value = Column(Float, nullable=False)
    daily_return = Column(Float, default=0.0)               # 日收益率
    cumulative_return = Column(Float, default=0.0)          # 累计收益率
    turnover = Column(Float, default=0.0)                   # 当日换手率

    __table_args__ = (
        UniqueConstraint("agent_id", "trade_date", name="uq_nav_agent_date"),
    )


class PositionSnapshot(Base):
    """每日持仓明细快照（每 agent 每日每只在仓标的一行）。"""
    __tablename__ = "position_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_id = Column(String(32), nullable=False)
    trade_date = Column(Date, nullable=False, index=True)
    code = Column(String(16), nullable=False)
    shares = Column(Float, nullable=False)
    price = Column(Float, nullable=False)
    value = Column(Float, nullable=False)
    weight = Column(Float, nullable=False)                  # 占总资产比重

    __table_args__ = (Index("ix_pos_agent_date", "agent_id", "trade_date"),)


class Prediction(Base):
    """大师每日量化预测：方向/目标幅度/概率 + 到期验证。"""
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_id = Column(String(32), nullable=False, index=True)
    trade_date = Column(Date, nullable=False, index=True)
    subject = Column(String(32), nullable=False)          # 预测标的：000300 / 创业板指
    horizon_days = Column(Integer, nullable=False)         # 预测期限（交易日）
    direction = Column(String(8), nullable=False)          # up / down / flat
    target_pct = Column(Float, nullable=False)             # 目标幅度（%），如 +5.0
    probability = Column(Float, nullable=False)            # 主观概率 0-100
    reasoning = Column(Text, nullable=False)
    # 到期验证
    actual_pct = Column(Float, nullable=True)              # 实际涨跌幅（%）
    hit = Column(Integer, nullable=True)                   # 1 命中 / 0 未中

    __table_args__ = (UniqueConstraint("agent_id", "trade_date", name="uq_pred_agent_date"),)


class Decision(Base):
    """每个 agent 每日的策略决策摘要（自然语言）。"""
    __tablename__ = "decisions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_id = Column(String(32), nullable=False, index=True)
    trade_date = Column(Date, nullable=False, index=True)
    summary = Column(Text, nullable=False)
    llm_text = Column(Text, nullable=True)               # LLM 大师口吻点评
    n_buys = Column(Integer, default=0)
    n_sells = Column(Integer, default=0)
    cash_ratio = Column(Float, default=0.0)

    __table_args__ = (UniqueConstraint("agent_id", "trade_date", name="uq_dec_agent_date"),)