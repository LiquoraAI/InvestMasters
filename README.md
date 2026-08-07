# InvestMasters 投资大师策略对决

四位投资大师风格在 **中国 A 股市场** 的策略对决，每位起步资金 **1000 万元**：

| Agent | 风格 | 核心理念 |
|-------|------|----------|
| 🦅 Ray Dalio（全天候） | 风险平价 | 跨增长/通胀场景均衡配置风险，低换手、ETF 为主 |
| 🐡 Warren Buffett（价值） | 质量价值 | 高 ROE、低估值、低负债、强护城河，集中持有、低换手 |
| 🦊 George Soros（反身性） | 动量择时 | 抓趋势与反身性反馈、高信念非对称下注、止损快 |
| 🦄 Cathie Wood（颠覆创新） | 高成长 | 高营收增速、高研发强度、颠覆赛道（电车/基因/AI/机器人/区块链），容忍高估值 |

## 架构

```
backend/   FastAPI + SQLAlchemy + akshare（沪深300成分股 + 主流ETF）
  app/data     akshare 数据层 + 本地 parquet 缓存
  app/agents   四位大师策略实现
  app/engine   回测/每日运行引擎
  app/api      dashboard 接口
frontend/  Vite + React + TypeScript + Recharts
```

## 快速开始

```bash
# 1. 后端
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/init_db.py        # 建库
python scripts/seed_universe.py   # 拉取沪深300成分股 + ETF 元数据
python scripts/run_backtest.py    # 跑一段历史，生成每日 NAV/持仓/决策

# 2. 启动 API
python -m app.main           # 或 uvicorn app.main:app --reload

# 3. 前端
cd ../frontend && npm install && npm run dev
```

## 每日运行

```bash
# 收盘后定时执行（cron / launchd）
cd backend && .venv/bin/python scripts/run_daily.py

# 或手动补跑一段区间（自动从库中最近快照接续，无需 --fresh）
.venv/bin/python scripts/run_backtest.py --start 2025-01-02 --end 2026-07-27
```

## 当前回测结果（2023-01-03 ~ 2026-07-27，各 1000 万起步）

| Agent | 期末总资产 | 累计收益 | 交易笔数 | 风格契合度 |
|-------|-----------|---------|---------|-----------|
| 🦄 Cathie Wood | ¥13.91M | **+39.1%** | 103 | 季度调仓，重仓 AI/半导体/电车/创新药 |
| 🦅 Ray Dalio | ¥11.54M | +15.4% | 19 | 65%债券+15%黄金+10%商品+8%权益，月度再平衡 |
| 🦊 George Soros | ¥10.24M | +2.4% | 1424 | 动量择时、防御 regime 降仓、趋势未破不退出 |
| 🐡 Warren Buffett | ¥8.13M | -18.7% | 81 | 月度调仓，高ROE低估值集中持有（2023-24 熊市拖累） |

> 注：2023-2024 为 A 股深度熊市，价值风格显著跑输属正常市场现象；本结果仅供策略研究，不构成投资建议。

## 策略设计要点

- **共用交易标的池**：沪深 300 成分股 + ~30 只主流 ETF（含国债/黄金/商品/行业/宽基）
- **每个 agent 每个交易日决策一次**：输入当日的行情、技术指标与基本面，输出目标仓位
- **执行价**：当日收盘价；A 股 T+1，分红再投资、印花税双边按 1‰ 模拟（卖出侧）
- **风控**：每个 agent 单只票敞口上限、行业集中度上限、最低现金比例