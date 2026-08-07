"""全局配置：路径、初始资金、交易成本与风控参数。"""
from __future__ import annotations

from pathlib import Path

# 路径
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent
DATA_CACHE_DIR = BACKEND_DIR / "data_cache"
DATA_CACHE_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = BACKEND_DIR / "invesmaster.db"
DB_URL = f"sqlite:///{DB_PATH}"

# 自动加载 backend/.env（INVEST_LLM_* 等），uvicorn 与 cron 均生效
try:
    from dotenv import load_dotenv
    load_dotenv(BACKEND_DIR / ".env")
except Exception:
    pass

# 各 agent 起始资金（元）
INITIAL_CAPITAL = 100_000_000.0

# 交易成本：A 股卖出印花税 1‰（双向简化为仅在卖出计），佣金双边各 0.25‰
STAMP_TAX = 0.001          # 卖出
COMMISSION = 0.00025       # 买卖各计
COMMISSION_MIN = 5.0       # 单笔最低佣金 5 元

# 基准日期：回测起始日
BACKTEST_START = "2023-01-03"
BACKTEST_END = "2024-12-31"

# 风控统一参数
MAX_SINGLE_POSITION_RATIO = 0.15   # 单只票占总资产上限 15%
MIN_CASH_RATIO = 0.02              # 最低现金比例 2%
NO_TRADE_BAND = 0.03               # 无交易带宽：目标市值偏离 <3% 总资产则不动（消除噪音调仓）