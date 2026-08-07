"""共用技术指标工具（动量/均线/波动率/趋势强度），纯 pandas 实现。"""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd


def ret_ndays(close: pd.Series, n: int) -> Optional[float]:
    if len(close) <= n:
        return None
    a = float(close.iloc[-1 - n])
    b = float(close.iloc[-1])
    if a <= 0:
        return None
    return b / a - 1.0


def ma(close: pd.Series, n: int) -> Optional[float]:
    if len(close) < n:
        return None
    return float(close.tail(n).mean())


def ma_series(close: pd.Series, n: int) -> pd.Series:
    return close.rolling(n, min_periods=n).mean()


def vol_annual(close: pd.Series, window: int = 20) -> Optional[float]:
    if len(close) < window + 2:
        return None
    logret = np.log(close / close.shift(1)).dropna().tail(window)
    if len(logret) < 5:
        return None
    return float(logret.std() * np.sqrt(252))


def rsi(close: pd.Series, n: int = 14) -> Optional[float]:
    if len(close) < n + 1:
        return None
    delta = close.diff().dropna().tail(n)
    gain = delta.clip(lower=0).mean()
    loss = (-delta.clip(upper=0)).mean()
    if loss == 0:
        return 100.0
    rs = gain / loss
    return float(100 - 100 / (1 + rs))


def trend_score(close: pd.Series) -> Optional[float]:
    """趋势强度：当前价对 20/60/120 日均线的偏离综合分，[-1, 1] 量纲归一。"""
    m20 = ma(close, 20)
    m60 = ma(close, 60)
    m120 = ma(close, 120)
    if m20 is None or m60 is None:
        return None
    last = float(close.iloc[-1])
    score = 0.0
    norm = lambda p, m: (p - m) / m if m and m > 0 else 0.0
    score += 0.4 * np.tanh(norm(last, m20) * 20)
    score += 0.35 * np.tanh(norm(last, m60) * 10)
    if m120 is not None:
        score += 0.25 * np.tanh(norm(last, m120) * 8)
    return float(np.clip(score, -1, 1))


def max_drawdown(close: pd.Series) -> Optional[float]:
    if len(close) < 2:
        return None
    peak = close.cummax()
    dd = (close - peak) / peak
    return float(dd.min())