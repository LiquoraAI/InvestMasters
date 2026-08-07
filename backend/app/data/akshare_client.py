"""akshare 数据访问层 + 本地 parquet 缓存。

akshare 接口偶尔变动且偶发超时，本模块对所有抓取做容错与本地缓存，
失败时返回空 DataFrame 并打 warning，保证回测流程不被中断。
"""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import List, Optional

import pandas as pd

from app.config import DATA_CACHE_DIR

log = logging.getLogger("invesmaster.data")

_AK = None  # 懒加载 akshare


def _ak():
    """懒加载 akshare，避免 import 时副作用。"""
    global _AK
    if _AK is None:
        import akshare as ak  # noqa
        _AK = ak
    return _AK


def _cache_path(name: str) -> Path:
    return DATA_CACHE_DIR / f"{name}.parquet"


def _save(df: pd.DataFrame, name: str) -> pd.DataFrame:
    if df is None or df.empty:
        return df
    df.to_parquet(_cache_path(name))
    return df


def _load(name: str) -> Optional[pd.DataFrame]:
    p = _cache_path(name)
    if p.exists():
        try:
            return pd.read_parquet(p)
        except Exception:
            return None
    return None


def _retry(fn, tries=4, delay=2.0):
    last = None
    for i in range(tries):
        try:
            return fn()
        except Exception as e:  # noqa
            last = e
            time.sleep(delay * (i + 1))
    log.warning("akshare 调用失败: %s", last)
    return None


# -------------------------------------------------------------------- #
# 沪深 300 成分股
# -------------------------------------------------------------------- #
def fetch_hs300_constituents() -> pd.DataFrame:
    """返回 DataFrame[code, name]。中证指数公司口径。"""
    cached = _load("hs300_cons")
    if cached is not None:
        return cached

    def _do():
        ak = _ak()
        df = ak.index_stock_cons_csindex(symbol="000300")
        # 列名: 成分券代码 / 成分券名称 / 上市交易所 / 纳入日期
        df = df.rename(columns={"成分券代码": "code", "成分券名称": "name"})
        df = df[["code", "name"]].copy()
        df["code"] = df["code"].astype(str).str.zfill(6)
        return df

    df = _retry(_do)
    if df is None:
        # 回退：另一接口
        def _do2():
            ak = _ak()
            df = ak.index_stock_cons(symbol="000300")
            cols = list(df.columns)
            # 常见列: 品种代码 / 品种名称
            df = df.rename(columns={cols[0]: "code", cols[1]: "name"})
            return df[["code", "name"]].assign(code=lambda x: x["code"].astype(str).str.zfill(6))

        df = _retry(_do2)
    if df is None or df.empty:
        log.error("无法获取沪深300成分，返回空表")
        return pd.DataFrame(columns=["code", "name"])
    return _save(df, "hs300_cons")


# -------------------------------------------------------------------- #
# 个股 / ETF 日线行情（前复权）
# -------------------------------------------------------------------- #
STD_COLS = ["date", "open", "high", "low", "close", "volume"]


def _norm_hist(df: pd.DataFrame) -> pd.DataFrame:
    """把 akshare 各种返回列名规范化为英文小写标准列。"""
    if df is None or df.empty:
        return pd.DataFrame(columns=STD_COLS)
    rename = {}
    for c in df.columns:
        cl = str(c)
        if cl in ("日期", "date"):
            rename[c] = "date"
        elif cl in ("开盘", "open"):
            rename[c] = "open"
        elif cl in ("最高", "high"):
            rename[c] = "high"
        elif cl in ("最低", "low"):
            rename[c] = "low"
        elif cl in ("收盘", "close"):
            rename[c] = "close"
        elif cl in ("成交量", "volume"):
            rename[c] = "volume"
    df = df.rename(columns=rename)
    keep = [c for c in STD_COLS if c in df.columns]
    df = df[keep].copy()
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    df = df.dropna(subset=["close"]).sort_values("date").reset_index(drop=True)
    return df


def fetch_daily(code: str, start: str, end: str, is_etf: bool = False) -> pd.DataFrame:
    """个股/ETF 前复权日线。start/end 形如 '20230101'。"""
    cache_key = f"daily_{code}"
    cached = _load(cache_key)
    need_end = pd.to_datetime(end)
    if cached is not None and not cached.empty:
        cached["date"] = pd.to_datetime(cached["date"]).dt.normalize()
        # 增量：若缓存最新日期 < need_end 再追加
        last = cached["date"].max()
        if last >= need_end:
            return cached[(cached["date"] >= pd.to_datetime(start)) & (cached["date"] <= need_end)].reset_index(drop=True)
        # 否则增量更新
        inc_start = (last + pd.Timedelta(days=1)).strftime("%Y%m%d")
        inc = _fetch_daily_once(code, inc_start, end, is_etf)
        if inc is not None and not inc.empty:
            df = pd.concat([cached, inc], ignore_index=True).drop_duplicates("date").sort_values("date").reset_index(drop=True)
            return _save(df, cache_key)[lambda x: (x["date"] >= pd.to_datetime(start)) & (x["date"] <= need_end)]
        return cached[(cached["date"] >= pd.to_datetime(start)) & (cached["date"] <= need_end)].reset_index(drop=True)

    df = _retry(lambda: _fetch_daily_once(code, start, end, is_etf))
    if df is None or df.empty:
        log.warning("行情为空: %s", code)
        return pd.DataFrame(columns=STD_COLS)
    return _save(df, cache_key)


def _sina_symbol(code: str) -> str:
    """新浪源前缀。
    个股: 60/68/90->sh, 00/30->sz, 8/4->bj
    基金/ETF: 51/50/56/58->sh, 15/16/18->sz
    """
    c = str(code).zfill(6)
    if c.startswith(("60", "68", "90", "51", "50", "56", "58")):
        return "sh" + c
    if c.startswith(("00", "30", "15", "16", "18")):
        return "sz" + c
    return "bj" + c  # 北交所


def _fetch_daily_once(code: str, start: str, end: str, is_etf: bool) -> pd.DataFrame:
    ak = _ak()
    if is_etf:
        # 优先东财 qfq，失败则回退新浪（全历史，客户端按日期过滤）
        try:
            df = ak.fund_etf_hist_em(symbol=code, period="daily", start_date=start, end_date=end, adjust="qfq")
            out = _norm_hist(df)
            if not out.empty:
                return out
        except Exception:
            pass
        sina = code if code.lower().startswith(("sh", "sz")) else _sina_symbol(code)
        df = ak.fund_etf_hist_sina(symbol=sina)
        out = _norm_hist(df)
        if out.empty:
            return out
        s = pd.to_datetime(start); e = pd.to_datetime(end)
        return out[(out["date"] >= s) & (out["date"] <= e)].reset_index(drop=True)
    # 个股用新浪源 qfq（东财源在本机偶发连接重置）
    sina = code if code.lower().startswith(("sh", "sz")) else _sina_symbol(code)
    df = ak.stock_zh_a_daily(symbol=sina, start_date=start, end_date=end, adjust="qfq")
    return _norm_hist(df)


# -------------------------------------------------------------------- #
# 个股基本面（ROE/毛利率/负债率）—— 单股取最新一期
# -------------------------------------------------------------------- #
def fetch_financial(code: str) -> pd.DataFrame:
    """返回财务指标**全季度序列** DataFrame：
    [report_date, available_date, roe, roe_ann, gross_margin, op_margin,
     revenue_growth, profit_growth, equity_ratio]

    - roe 为年内累计值 -> roe_ann = roe * 12/month 年化，便于跨期比较
    - available_date = 报告期 + 90 天（近似实际披露时间），避免未来函数
    失败返回空 DataFrame。
    """
    cache_key = f"fin2_{code}"
    cached = _load(cache_key)
    if cached is not None and not cached.empty:
        return cached

    def _do():
        ak = _ak()
        return ak.stock_financial_analysis_indicator(symbol=code, start_year="2019")

    df = _retry(_do)
    if df is None or df.empty:
        return pd.DataFrame()

    mapping = {
        "净资产收益率(%)": "roe",
        "销售毛利率(%)": "gross_margin",
        "主营业务利润率(%)": "op_margin",
        "主营业务收入增长率(%)": "revenue_growth",
        "净利润增长率(%)": "profit_growth",
        "股东权益比率(%)": "equity_ratio",
    }
    out = pd.DataFrame()
    out["report_date"] = pd.to_datetime(df["日期"])
    for src, dst in mapping.items():
        if src in df.columns:
            out[dst] = pd.to_numeric(df[src], errors="coerce")
        else:
            out[dst] = float("nan")
    month = out["report_date"].dt.month.clip(lower=1)
    out["roe_ann"] = out["roe"] * 12.0 / month
    out["available_date"] = out["report_date"] + pd.Timedelta(days=90)
    out = out.sort_values("report_date").reset_index(drop=True)
    return _save(out, cache_key)


# -------------------------------------------------------------------- #
# 估值（PE / PB 历史序列）—— lg 接口
# -------------------------------------------------------------------- #
def fetch_valuation(code: str) -> pd.DataFrame:
    """返回 DataFrame[date, pe, pb]（百度财经口径，TTM）。失败返回空。"""
    cache_key = f"val_{code}"
    cached = _load(cache_key)
    if cached is not None and not cached.empty:
        return cached

    def _get(indicator: str):
        def _do():
            ak = _ak()
            df = ak.stock_zh_valuation_baidu(symbol=code, indicator=indicator, period="全部")
            if df is None or df.empty:
                return None
            df = df.rename(columns={"value": indicator})
            df["date"] = pd.to_datetime(df["date"]).dt.normalize()
            return df[["date", indicator]]
        return _retry(_do)

    pe = _get("市盈率(TTM)")
    pb = _get("市净率")
    frames = []
    if pe is not None and not pe.empty:
        frames.append(pe)
    if pb is not None and not pb.empty:
        frames.append(pb)
    if not frames:
        return pd.DataFrame(columns=["date", "pe", "pb"])
    df = frames[0]
    for f in frames[1:]:
        df = df.merge(f, on="date", how="outer")
    df = df.rename(columns={"市盈率(TTM)": "pe", "市净率": "pb"})
    df = df.sort_values("date").reset_index(drop=True)
    cols = [c for c in ["date", "pe", "pb"] if c in df.columns]
    return _save(df[cols], cache_key)


# -------------------------------------------------------------------- #
# ETF 实时（用于补充 ETF 中文名称）
# -------------------------------------------------------------------- #
def fetch_etf_spot_all() -> pd.DataFrame:
    """所有 ETF 实时（代码/名称）。失败返回空。"""
    cached = _load("etf_spot")
    if cached is not None:
        return cached

    def _do():
        ak = _ak()
        df = ak.fund_etf_spot_em()
        if df is None or df.empty:
            return None
        rename = {}
        for c in df.columns:
            cl = str(c)
            if "代码" in cl:
                rename[c] = "code"
            elif "名称" in cl:
                rename[c] = "name"
        df = df.rename(columns=rename)
        return df[["code", "name"]].assign(code=lambda x: x["code"].astype(str).str.zfill(6))

    df = _retry(_do)
    if df is None or df.empty:
        return pd.DataFrame(columns=["code", "name"])
    return _save(df, "etf_spot")


__all__: List[str] = [
    "fetch_hs300_constituents",
    "fetch_daily",
    "fetch_financial",
    "fetch_valuation",
    "fetch_etf_spot_all",
]