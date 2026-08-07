"""用户提问中的个股识别与实时资料查询（akshare）。

- find_stock_in_text: 从问题里匹配 A 股名称/代码（全市场代码表，每日缓存）
- get_stock_brief: 实时行情快照 + 最近新闻（stock_news_em），供大师点评非持仓股
"""
from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional, Tuple

import pandas as pd
import requests

from app.data import akshare_client as akc

log = logging.getLogger("invesmaster.lookup")

_code_map: Optional[pd.DataFrame] = None
_code_map_ts: float = 0.0
_spot_cache: Tuple[float, Optional[pd.DataFrame]] = (0.0, None)
_hk_cache: Tuple[float, Optional[pd.DataFrame]] = (0.0, None)
_us_cache: Tuple[float, Optional[pd.DataFrame]] = (0.0, None)


def _load_code_map() -> pd.DataFrame:
    """全 A 股代码-名称表，缓存 24h。"""
    global _code_map, _code_map_ts
    if _code_map is not None and time.time() - _code_map_ts < 86400:
        return _code_map
    cached = akc._load("a_code_name")
    if cached is not None and not cached.empty:
        _code_map = cached
        _code_map_ts = time.time()
        return cached
    ak = akc._ak()
    df = ak.stock_info_a_code_name()
    df = df.rename(columns={"code": "code", "name": "name"})
    df["code"] = df["code"].astype(str).str.zfill(6)
    df = df[["code", "name"]].dropna()
    akc._save(df, "a_code_name")
    _code_map = df
    _code_map_ts = time.time()
    return df


def _strip_prefix(name: str) -> str:
    """去掉新股/除权临时前缀：N长鑫/C长鑫/XD茅台/XR/DR -> 本体名。"""
    import re
    return re.sub(r"^(N|C|XD|XR|DR)", "", name)


# 常用股两字/习惯简称别名表（表名无法子串匹配时兜底）
ALIASES = {
    "茅台": "600519", "宁德": "300750", "招行": "600036", "工行": "601398",
    "平安": "601318", "万科": "000002", "格力": "000651", "美的": "000333",
    "恒瑞": "600276", "中兴": "000063", "中芯": "688981", "海康": "002415",
    "隆基": "601012", "紫金": "601899", "神华": "601088", "白药": "000538",
    "汾酒": "600809", "老窖": "000568", "五粮": "000858", "比亚迪": "002594",
}


def find_stock_in_text(text: str) -> Optional[Tuple[str, str]]:
    """从文本中找 A 股标的。返回 (code, name) 或 None。
    优先 6 位代码 → 别名表 → 名称/去前缀/后缀（≥3字）匹配。"""
    import re
    m = re.search(r"(?<!\d)(60\d{4}|00\d{4}|30\d{4}|68\d{4})(?!\d)", text)
    df = _load_code_map()
    if m:
        code = m.group(1)
        row = df[df["code"] == code]
        if not row.empty:
            return code, str(row.iloc[0]["name"])
        return code, code
    # 别名表
    for alias, code in ALIASES.items():
        if alias in text:
            row = df[df["code"] == code]
            if not row.empty:
                return code, str(row.iloc[0]["name"])
    best = None
    for _, row in df.iterrows():
        raw = str(row["name"])
        cands = {raw, _strip_prefix(raw)}
        if len(raw) >= 4:
            cands.add(raw[1:])
        if len(raw) >= 5:
            cands.add(raw[2:])
        for cand in cands:
            if len(cand) >= 2 and cand in text:
                if best is None or len(cand) > len(best[1]):
                    best = (str(row["code"]), raw)
                break
    return best


def _spot_df() -> Optional[pd.DataFrame]:
    """全市场实时快照，缓存 60s。"""
    global _spot_cache
    ts, df = _spot_cache
    if df is not None and time.time() - ts < 60:
        return df
    try:
        ak = akc._ak()
        df = ak.stock_zh_a_spot_em()
        _spot_cache = (time.time(), df)
        return df
    except Exception as e:  # noqa
        log.warning("spot 获取失败: %s", e)
        return None


def get_stock_brief(code: str, name: str) -> Dict:
    """实时行情 + 近 3 条新闻。任一来源失败则降级。"""
    brief: Dict = {"code": code, "name": name}

    df = _spot_df()
    if df is not None:
        hit = df[df["代码"].astype(str).str.contains(code)]
        if not hit.empty:
            r = hit.iloc[0]
            for col, key in [("最新价", "price"), ("涨跌幅", "pct_chg"), ("市盈率-动态", "pe"),
                             ("总市值", "mkt_cap"), ("52周最高", "high_52w"), ("52周最低", "low_52w")]:
                if col in df.columns and pd.notna(r.get(col)):
                    brief[key] = float(r[col]) if col != "总市值" else float(r[col]) / 1e8

    try:
        ak = akc._ak()
        ndf = ak.stock_news_em(symbol=code)
        if ndf is not None and not ndf.empty:
            news: List[Dict] = []
            for _, r in ndf.head(3).iterrows():
                news.append({
                    "title": str(r.get("新闻标题", "")),
                    "content": str(r.get("新闻内容", ""))[:200],
                    "date": str(r.get("发布时间", ""))[:16],
                    "source": str(r.get("文章来源", "")),
                })
            brief["news"] = news
    except Exception as e:  # noqa
        log.warning("个股新闻获取失败 %s: %s", code, e)

    return brief


def format_brief_block(brief: Dict, in_portfolio: bool) -> str:
    """格式化为注入 prompt 的标的资料块。"""
    lines = [f"【用户询问的标的：{brief['name']}（{brief['code']}）——{'在你的持仓中' if in_portfolio else '不在你的持仓中'}】"]
    if "price" in brief:
        s = f"最新价 {brief['price']}"
        if "pct_chg" in brief:
            s += f"（{brief['pct_chg']:+.2f}%）"
        if "pe" in brief:
            s += f"，动态PE {brief['pe']:.1f}"
        if "mkt_cap" in brief:
            s += f"，总市值 {brief['mkt_cap']:.0f} 亿"
        lines.append(s)
    for i, n in enumerate(brief.get("news", []), 1):
        lines.append(f"新闻{i}（{n['date']} {n['source']}）：{n['title']}——{n['content']}")
    return "\n".join(lines)

def _f(v) -> Optional[float]:
    if v is None:
        return None
    try:
        f = float(v)
        return None if pd.isna(f) else f
    except (TypeError, ValueError):
        return None


def compute_valuation_anchor(code: str) -> Dict:
    """量化估值锚：真实 PE/PB/增速 + 历史分位 + 两种估值框架的具体数字。

    框架A（格雷厄姆/价值）：合理PE = 8.5 + 2g，安全边际价 = 合理价 × 0.7
    框架B（五年折现/成长）：EPS 按 g 增长5年，退出PE按增长分档，10%折现回今天
    """
    out: Dict = {}
    df = _spot_df()
    price = pe = pb = None
    if df is not None:
        hit = df[df["代码"].astype(str).str.contains(code)]
        if not hit.empty:
            r = hit.iloc[0]
            price = _f(r.get("最新价"))
            pe = _f(r.get("市盈率-动态"))
            pb = _f(r.get("市净率"))
            out["price"] = price
            out["pe"] = pe
            out["pb"] = pb
            mc = _f(r.get("总市值"))
            if mc:
                out["mkt_cap_yi"] = mc / 1e8

    fin = akc.fetch_financial(code)
    g = None
    if fin is not None and not fin.empty:
        latest = fin.iloc[-1]
        rg = _f(latest.get("profit_growth"))
        rv = _f(latest.get("revenue_growth"))
        roe = _f(latest.get("roe_ann")) or _f(latest.get("roe"))
        out["profit_growth"] = rg
        out["revenue_growth"] = rv
        out["roe"] = roe
        base_g = rg if rg and rg > 0 else (rv if rv and rv > 0 else None)
        if base_g:
            g = float(min(max(base_g, 0), 40))
            out["g_used"] = g

    try:
        val = akc.fetch_valuation(code)
        if val is not None and not val.empty and pe:
            hist = val[val["date"] >= (pd.Timestamp.now() - pd.Timedelta(days=365 * 5))]["pe"].dropna()
            hist = hist[hist > 0]
            if len(hist) > 20:
                out["pe_percentile"] = float((hist < pe).mean() * 100)
                out["pe_hist_median"] = float(hist.median())
    except Exception:
        pass

    if price and pe and pe > 0:
        eps = price / pe
        out["eps_ttm"] = round(eps, 2)
        if g is not None:
            fair_pe = 8.5 + 2 * g
            fair_a = eps * fair_pe
            out["graham"] = {
                "fair_pe": round(fair_pe, 1),
                "fair_price": round(fair_a, 2),
                "safety_price": round(fair_a * 0.7, 2),
                "upside_pct": round((fair_a / price - 1) * 100, 1),
            }
            exit_pe = 35 if g >= 30 else (25 if g >= 15 else 15)
            fv = eps * (1 + g / 100) ** 5 * exit_pe / (1.10 ** 5)
            out["dcf5"] = {
                "exit_pe": exit_pe,
                "fair_price": round(fv, 2),
                "upside_pct": round((fv / price - 1) * 100, 1),
            }
    return out


def format_anchor_block(a: Dict, name: str) -> str:
    """格式化量化估值锚文本块。"""
    if not a:
        return ""
    lines = [f"【量化估值锚：{name}（基于真实数据计算，供你给出量化回答）】"]
    if a.get("price"):
        s = f"现价 {a['price']}"
        if a.get("pe"):
            s += f"，动态PE {a['pe']:.1f}"
        if a.get("pb"):
            s += f"，PB {a['pb']:.1f}"
        if a.get("mkt_cap_yi"):
            s += f"，总市值 {a['mkt_cap_yi']:.0f}亿"
        lines.append(s)
    if a.get("pe_percentile") is not None:
        lines.append(f"PE 历史分位 {a['pe_percentile']:.0f}%（近5年中位数 {a.get('pe_hist_median', 0):.1f}）")
    if a.get("profit_growth") is not None:
        lines.append(f"净利润增速 {a['profit_growth']:+.1f}%，营收增速 {(a.get('revenue_growth') or 0):+.1f}%，ROE(年化) {(a.get('roe') or 0):.1f}%")
    if a.get("graham"):
        g = a["graham"]
        lines.append(f"价值框架（格雷厄姆，合理PE {g['fair_pe']}）：合理价 {g['fair_price']} 元，"
                     f"安全边际价 {g['safety_price']} 元（较现价 {g['upside_pct']:+.1f}%）")
    if a.get("dcf5"):
        d = a["dcf5"]
        lines.append(f"成长框架（5年折现，退出PE {d['exit_pe']}）：合理价 {d['fair_price']} 元"
                     f"（较现价 {d['upside_pct']:+.1f}%）")
    if len(lines) == 1:
        return ""
    return "\n".join(lines)


def compute_valuation_anchor_safe(code: str, name: str) -> str:
    try:
        return format_anchor_block(compute_valuation_anchor(code), name)
    except Exception:
        return ""


def _fetch_with_timeout(fn, timeout: int = 15):
    """带硬超时的调用（东财限流时会挂起，防止阻塞 API）。超时线程泄漏可接受。"""
    import concurrent.futures
    ex = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    fut = ex.submit(fn)
    try:
        return fut.result(timeout=timeout)
    finally:
        ex.shutdown(wait=False)


def _refresh_market(market: str) -> Optional[pd.DataFrame]:
    """同步拉取市场快照（慢，可能 ~60s）。成功则落盘 + 更新内存。"""
    global _hk_cache, _us_cache
    ak = akc._ak()
    fn = ak.stock_hk_spot_em if market == "hk" else ak.stock_us_spot_em
    try:
        df = fn()
        if df is None or df.empty:
            return None
        akc._save(df, f"{market}_spot")
        if market == "hk":
            _hk_cache = (time.time(), df)
        else:
            _us_cache = (time.time(), df)
        return df
    except Exception as e:  # noqa
        log.warning("%s spot 刷新失败: %s", market, e)
        return None


def _market_df(market: str) -> Optional[pd.DataFrame]:
    """取港股/美股快照：内存(120s) -> parquet(<6h 直接用+后台异步刷新) -> 同步拉取。"""
    import threading
    cache = _hk_cache if market == "hk" else _us_cache
    ts, df = cache
    if df is not None and time.time() - ts < 120:
        return df

    stale = akc._load(f"{market}_spot")
    if stale is not None and not stale.empty:
        age = time.time() - akc._cache_path(f"{market}_spot").stat().st_mtime
        # 落盘快照直接可用；超过 6 小时则后台异步刷新（不阻塞请求）
        if market == "hk":
            globals()["_hk_cache"] = (time.time(), stale)
        else:
            globals()["_us_cache"] = (time.time(), stale)
        if age > 6 * 3600:
            threading.Thread(target=_refresh_market, args=(market,), daemon=True).start()
        return stale

    # 完全没有快照（首次）：只能同步拉
    return _refresh_market(market)


def find_in_market(text: str, market: str) -> Optional[Tuple[str, str]]:
    """在港股/美股快照表中按名称/代码匹配。返回 (code, name)。"""
    df = _market_df(market)
    if df is None or df.empty:
        return None
    code_col = "代码" if "代码" in df.columns else df.columns[1]
    name_col = "名称" if "名称" in df.columns else df.columns[2]
    best = None
    for _, row in df.iterrows():
        raw = str(row[name_col])
        code = str(row[code_col])
        matched = False
        for cand in {raw, _strip_prefix(raw)}:
            if len(cand) >= 2 and cand in text:
                matched = True
                score_len = len(cand)
                break
        if not matched:
            # 代码匹配：港股 00700 / 美股取点号后段 ticker（NVDA）
            base = code.split(".")[-1] if "." in code else code
            if len(base) >= 2 and base in text:
                matched = True
                score_len = len(base)
        if matched and (best is None or score_len > len(best[1])):
            best = (code, raw)
    return best


def get_market_brief(code: str, name: str, market: str) -> Dict:
    """港股/美股标的实时行情（快照表内字段，有什么取什么）。"""
    brief: Dict = {"code": code, "name": name, "market": market}
    df = _market_df(market)
    if df is None or df.empty:
        return brief
    code_col = "代码" if "代码" in df.columns else df.columns[1]
    hit = df[df[code_col].astype(str) == code]
    if hit.empty:
        hit = df[df[code_col].astype(str).str.contains(code.split(".")[0], na=False)]
    if hit.empty:
        return brief
    r = hit.iloc[0]
    for col, key in [("最新价", "price"), ("涨跌幅", "pct_chg"), ("市盈率", "pe"),
                     ("市盈率-动态", "pe"), ("市净率", "pb"), ("总市值", "mkt_cap"),
                     ("52周最高", "high_52w"), ("52周最低", "low_52w")]:
        if col in df.columns:
            v = _f(r.get(col))
            if v is not None:
                brief[key] = v
    if "mkt_cap" in brief:
        brief["mkt_cap_yi"] = brief.pop("mkt_cap") / 1e8
    return brief


MARKET_LABEL = {"a": "A股", "hk": "港股", "us": "美股"}


def format_market_brief_block(brief: Dict, in_portfolio: bool) -> str:
    mkt = MARKET_LABEL.get(brief.get("market", "a"), "A股")
    lines = [f"【用户询问的标的：{brief['name']}（{mkt} {brief['code']}）——{'在你的持仓中' if in_portfolio else '不在你的持仓中'}】"]
    if "price" in brief:
        s = f"最新价 {brief['price']}"
        if "pct_chg" in brief:
            s += f"（{brief['pct_chg']:+.2f}%）"
        if "pe" in brief:
            s += f"，PE {brief['pe']:.1f}"
        if "pb" in brief:
            s += f"，PB {brief['pb']:.1f}"
        if "mkt_cap_yi" in brief:
            s += f"，总市值 {brief['mkt_cap_yi']:.0f}亿（当地货币）"
        lines.append(s)
    return "\n".join(lines)


# 名称本身是日常用语的公司：仅当没有任何其他标的命中时才采用
WEAK_NAMES = {"值得买", "老百姓", "太平洋", "大智慧", "好当家"}


def find_stock_anywhere(text: str):
    """三市场识别标的，全局最长匹配优先（避免 A股短名误命中，如'值得买入'撞上'值得买'）。
    返回 (market, code, name) 或 None。同长度时 A股 > 港股 > 美股。"""
    cands = []
    h = find_stock_in_text(text)
    if h:
        cands.append((len(h[1]), 0, "a", h[0], h[1]))
    h = find_in_market(text, "hk")
    if h:
        cands.append((len(h[1]), 1, "hk", h[0], h[1]))
    h = find_in_market(text, "us")
    if h:
        cands.append((len(h[1]), 2, "us", h[0], h[1]))
    if not cands:
        return None
    strong = [c for c in cands if c[4] not in WEAK_NAMES]
    pool = strong if strong else cands
    pool.sort(key=lambda x: (-x[0], x[1]))
    _, _, market, code, name = pool[0]
    return (market, code, name)
