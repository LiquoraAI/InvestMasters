"""引擎工具：成本计算、手数取整、交易日历。"""
from __future__ import annotations

from typing import Optional, Tuple

import pandas as pd

from app.config import COMMISSION, COMMISSION_MIN, STAMP_TAX


def trade_cost(value: float, side: str) -> float:
    """双边成本：佣金双边各计，卖出另加印花税 1‰。"""
    comm = max(value * COMMISSION, COMMISSION_MIN)
    tax = STAMP_TAX * value if side == "sell" else 0.0
    return comm + tax


def to_lot(shares: float, round_mode: str = "nearest") -> float:
    """A 股最小 100 股整数。round_mode: floor/ceil/nearest。
    小数仓位（如清仓残余）允许清仓到 0。
    """
    if shares <= 0:
        return 0.0
    if round_mode == "floor":
        return float(int(shares // 100) * 100)
    if round_mode == "ceil":
        return float(((int(shares) + 99) // 100) * 100)
    # nearest
    return float(round(shares / 100) * 100)


def trading_dates_from(df_dict: dict, start: str, end: str) -> list:
    """用 universe 价格字典的并集日期作为交易日历。优先 510300。"""
    base = df_dict.get("510300")
    if base is not None and not base.empty:
        d = base
    else:
        # 取任意一个有数据的
        for k, v in df_dict.items():
            if v is not None and not v.empty:
                d = v
                break
        else:
            return []
    s = pd.to_datetime(start)
    e = pd.to_datetime(end)
    return [_.to_pydatetime().date() for _ in d["date"] if s <= _ <= e]