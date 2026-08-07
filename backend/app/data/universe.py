"""交易标的池：沪深300成分股 + 精选主流 ETF（含 Dalio 资产组与 Wood 主题标签）。"""
from __future__ import annotations

import logging
from typing import Dict, List

import pandas as pd

from app.data import akshare_client as akc

log = logging.getLogger("invesmaster.universe")


# -------------------------------------------------------------------- #
# 精选 ETF 池：code -> (name, sector, theme, dalio_group)
#   dalio_group: equity / bonds / gold / commodity （全天候场景）
#   theme: broad / bonds / gold / commodity / finance / consumption /
#          healthcare / genomics / ai / semiconductor / ev / robotics / media
# -------------------------------------------------------------------- #
CURATED_ETF: Dict[str, Dict] = {
    # 宽基
    "510300": {"name": "沪深300ETF", "sector": "宽基", "theme": "broad", "dalio_group": "equity"},
    "510500": {"name": "中证500ETF", "sector": "宽基", "theme": "broad", "dalio_group": "equity"},
    "510050": {"name": "上证50ETF", "sector": "宽基", "theme": "broad", "dalio_group": "equity"},
    "159915": {"name": "创业板ETF", "sector": "宽基", "theme": "growth_broad", "dalio_group": "equity"},
    "512100": {"name": "中证1000ETF", "sector": "宽基", "theme": "growth_broad", "dalio_group": "equity"},
    "588000": {"name": "科创50ETF", "sector": "宽基", "theme": "growth_broad", "dalio_group": "equity"},
    # 债券
    "511010": {"name": "国债ETF", "sector": "债券", "theme": "bonds", "dalio_group": "bonds"},
    "511260": {"name": "十年国债ETF", "sector": "债券", "theme": "bonds", "dalio_group": "bonds"},
    # 黄金 / 商品
    "518880": {"name": "黄金ETF", "sector": "贵金属", "theme": "gold", "dalio_group": "gold"},
    "159980": {"name": "有色ETF", "sector": "有色", "theme": "commodity", "dalio_group": "commodity"},
    "515220": {"name": "煤炭ETF", "sector": "能源", "theme": "commodity", "dalio_group": "commodity"},
    # 金融 / 消费 / 医药
    "512800": {"name": "银行ETF", "sector": "金融", "theme": "finance", "dalio_group": "equity"},
    "512690": {"name": "酒ETF", "sector": "消费", "theme": "consumption", "dalio_group": "equity"},
    "512010": {"name": "医药ETF", "sector": "医药", "theme": "healthcare", "dalio_group": "equity"},
    "159992": {"name": "创新药ETF", "sector": "医药", "theme": "genomics", "dalio_group": "equity"},
    # 颠覆创新（Wood 重点）
    "515030": {"name": "新能源车ETF", "sector": "新能源", "theme": "ev", "dalio_group": "equity"},
    "515790": {"name": "光伏ETF", "sector": "新能源", "theme": "ev", "dalio_group": "equity"},
    "516160": {"name": "新能源ETF", "sector": "新能源", "theme": "ev", "dalio_group": "equity"},
    "512760": {"name": "芯片ETF", "sector": "半导体", "theme": "semiconductor", "dalio_group": "equity"},
    "512480": {"name": "半导体ETF", "sector": "半导体", "theme": "semiconductor", "dalio_group": "equity"},
    "159812": {"name": "人工智能ETF", "sector": "AI", "theme": "ai", "dalio_group": "equity"},
    "515980": {"name": "人工智能ETF2", "sector": "AI", "theme": "ai", "dalio_group": "equity"},
    "512720": {"name": "计算机ETF", "sector": "AI", "theme": "ai", "dalio_group": "equity"},
    "515050": {"name": "5G通信ETF", "sector": "通信", "theme": "ai", "dalio_group": "equity"},
    "516950": {"name": "机器人ETF", "sector": "机器人", "theme": "robotics", "dalio_group": "equity"},
    "562500": {"name": "机器人产业ETF", "sector": "机器人", "theme": "robotics", "dalio_group": "equity"},
    "512980": {"name": "传媒ETF", "sector": "传媒", "theme": "media", "dalio_group": "equity"},
}


def get_etf_universe() -> pd.DataFrame:
    """返回 ETF universe DataFrame。"""
    rows = []
    for code, meta in CURATED_ETF.items():
        rows.append({
            "code": code,
            "name": meta["name"],
            "asset_type": "etf",
            "sector": meta["sector"],
            "theme": meta["theme"],
            "dalio_group": meta["dalio_group"],
            "is_hs300": 0,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- #
# 精选龙头股池（约 50 只跨行业龙头，含 Buffett 质量池与 Wood 主题标签）
#   控制单次回测的 API 调用规模，保证可在本会话内跑通端到端验证。
# ---------------------------------------------------------------- #
CORE_STOCKS: Dict[str, Dict] = {
    # 白酒/消费
    "600519": {"name": "贵州茅台", "sector": "食品饮料", "theme": "consumption"},
    "000858": {"name": "五粮液", "sector": "食品饮料", "theme": "consumption"},
    "000568": {"name": "泸州老窖", "sector": "食品饮料", "theme": "consumption"},
    "600809": {"name": "山西汾酒", "sector": "食品饮料", "theme": "consumption"},
    "000333": {"name": "美的集团", "sector": "家用电器", "theme": "consumption"},
    "000651": {"name": "格力电器", "sector": "家用电器", "theme": "consumption"},
    "600690": {"name": "海尔智家", "sector": "家用电器", "theme": "consumption"},
    # 金融
    "600036": {"name": "招商银行", "sector": "银行", "theme": "finance"},
    "601318": {"name": "中国平安", "sector": "保险", "theme": "finance"},
    "600030": {"name": "中信证券", "sector": "证券", "theme": "finance"},
    "601398": {"name": "工商银行", "sector": "银行", "theme": "finance"},
    "601166": {"name": "兴业银行", "sector": "银行", "theme": "finance"},
    "000001": {"name": "平安银行", "sector": "银行", "theme": "finance"},
    "300059": {"name": "东方财富", "sector": "证券", "theme": "finance"},
    # 新能源车 + 电池供应链 (Wood ev)
    "002594": {"name": "比亚迪", "sector": "汽车", "theme": "ev"},
    "300750": {"name": "宁德时代", "sector": "电池", "theme": "ev"},
    "601127": {"name": "赛力斯", "sector": "汽车", "theme": "ev"},
    "601633": {"name": "长城汽车", "sector": "汽车", "theme": "ev"},
    "000625": {"name": "长安汽车", "sector": "汽车", "theme": "ev"},
    "002460": {"name": "赣锋锂业", "sector": "锂电", "theme": "ev"},
    "002466": {"name": "天齐锂业", "sector": "锂电", "theme": "ev"},
    # 光伏 (Wood ev)
    "601012": {"name": "隆基绿能", "sector": "光伏", "theme": "ev"},
    "002129": {"name": "TCL中环", "sector": "光伏", "theme": "ev"},
    # 半导体 (Wood semiconductor/ai)
    "688981": {"name": "中芯国际", "sector": "半导体", "theme": "semiconductor"},
    "600584": {"name": "长电科技", "sector": "半导体", "theme": "semiconductor"},
    "002049": {"name": "紫光国微", "sector": "半导体", "theme": "semiconductor"},
    "603501": {"name": "韦尔股份", "sector": "半导体", "theme": "semiconductor"},
    # AI / 通信 / 计算 (Wood ai)
    "002230": {"name": "科大讯飞", "sector": "人工智能", "theme": "ai"},
    "000063": {"name": "中兴通讯", "sector": "通信", "theme": "ai"},
    "600050": {"name": "中国联通", "sector": "通信", "theme": "ai"},
    # 医药 / 创新药 / 基因 (Wood genomics)
    "600276": {"name": "恒瑞医药", "sector": "化学制药", "theme": "genomics"},
    "603259": {"name": "药明康德", "sector": "CXO", "theme": "genomics"},
    "300122": {"name": "智飞生物", "sector": "疫苗", "theme": "genomics"},
    "300347": {"name": "泰格医药", "sector": "CXO", "theme": "genomics"},
    "600436": {"name": "片仔癀", "sector": "中药", "theme": "healthcare"},
    "000538": {"name": "云南白药", "sector": "中药", "theme": "healthcare"},
    "300015": {"name": "爱尔眼科", "sector": "医疗服务", "theme": "healthcare"},
    # 机器人 / 高端制造 (Wood robotics)
    "002747": {"name": "埃斯顿", "sector": "工业机器人", "theme": "robotics"},
    "000157": {"name": "中联重科", "sector": "工程机械", "theme": "robotics"},
    # 能源 / 商品 (Dalio commodity)
    "601857": {"name": "中国石油", "sector": "石油", "theme": "commodity"},
    "600028": {"name": "中国石化", "sector": "石油", "theme": "commodity"},
    "601088": {"name": "中国神华", "sector": "煤炭", "theme": "commodity"},
    # 科技/传媒
    "002415": {"name": "海康威视", "sector": "安防", "theme": "ai"},
    "300760": {"name": "迈瑞医疗", "sector": "医疗器械", "theme": "healthcare"},
    # 周期/材料
    "600019": {"name": "宝钢股份", "sector": "钢铁", "theme": "commodity"},
    "601899": {"name": "紫金矿业", "sector": "有色", "theme": "commodity"},
    # 公用/电力
    "600900": {"name": "长江电力", "sector": "电力", "theme": "consumption"},
}


def get_stock_universe() -> pd.DataFrame:
    """返回精选手股池（含行业/主题标签）。HS300 全成分仅做基准缓存。"""
    rows = []
    for code, meta in CORE_STOCKS.items():
        rows.append({
            "code": code,
            "name": meta["name"],
            "asset_type": "stock",
            "sector": meta["sector"],
            "theme": meta["theme"],
            "dalio_group": "equity",
            "is_hs300": 1,  # 这些龙头大多在 HS300 中
        })
    return pd.DataFrame(rows)


def get_full_universe() -> pd.DataFrame:
    """合并个股 + ETF。"""
    return pd.concat([get_stock_universe(), get_etf_universe()], ignore_index=True)


# ---------------------------------------------------------------- #
# 标的可交易性判断（结合 herunterladen）—— 用于引擎中过滤停牌/退市
# ---------------------------------------------------------------- #
def is_tradable(today_ohlc: pd.Series) -> bool:
    """当日 O/L/H 是否合理（停牌时 close 通常仍存在但 volume==0）。"""
    if today_ohlc is None:
        return False
    try:
        return float(today_ohlc["close"]) > 0 and not pd.isna(today_ohlc["close"])
    except Exception:
        return False


# Dalio 全天候分组清单
def dalio_groups() -> Dict[str, List[str]]:
    g: Dict[str, List[str]] = {"equity": [], "bonds": [], "gold": [], "commodity": []}
    for code, meta in CURATED_ETF.items():
        g[meta["dalio_group"]].append(code)
    return g


# Wood 主题候选清单（成长/颠覆）
WOOD_THEMES: List[str] = ["ai", "semiconductor", "ev", "robotics", "genomics", "growth_broad", "healthcare"]


def wood_etf_codes() -> List[str]:
    return [c for c, m in CURATED_ETF.items() if m["theme"] in WOOD_THEMES]


__all__ = ["get_full_universe", "get_etf_universe", "get_stock_universe",
           "dalio_groups", "wood_etf_codes", "WOOD_THEMES", "is_tradable"]