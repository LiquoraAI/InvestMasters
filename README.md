# InvestMasters 投资大师策略对决

[**在线试用 InvestMasters ↗**](https://go.liquora.ai/)　·　[反馈问题](https://github.com/LiquoraAI/InvestMasters/issues/new)

欢迎切换时间区间，比较四种模拟策略的净值走势。点击人物卡片可以查看持仓、交易记录和策略点评。

四位投资大师风格在 **中国 A 股市场** 的策略对决，每位起步资金 **1 亿元**：

![InvestMasters 竞技场](docs/arena.png)

| Agent | 风格 | 核心理念 |
|-------|------|----------|
| 🦅 Ray Dalio（瑞·达里奥 / 全天候） | 风险平价 | 跨增长/通胀场景均衡配置风险，低换手、ETF 为主 |
| 🐡 Warren Buffett（沃伦·巴菲特 / 价值） | 质量价值 | 高 ROE、低估值、低负债、强护城河，集中持有、低换手 |
| 🦊 George Soros（乔治·索罗斯 / 反身性） | 动量择时 | 抓趋势与反身性反馈、高信念非对称下注、止损快 |
| 🦄 Cathie Wood（凯茜·伍德 / 颠覆创新） | 高成长 | 高营收增速、高研发强度、颠覆赛道（电车/基因/AI/机器人/区块链），容忍高估值 |

## 在线演示

![四种模拟策略与沪深 300 的区间净值曲线](docs/screenshots/comparison.png)

在「大师雪茄廊」里输入同一个问题，看看不同策略会从哪些角度展开讨论。

![大师雪茄廊的讨论入口与示例问题](docs/screenshots/lounge.png)

截图来自在线演示，展示的是模拟结果。人物为 AI 生成的插画，观点由模型模拟，仅供研究和体验。

## 核心功能

- **四位大师每日自动决策**：规则化策略引擎（风险平价/质量价值/反身性动量/颠覆创新），收盘后自动跑
- **Daily Reflection（每日反省）**：LLM 以大师本人第一人称口吻，基于当日真实交易/持仓/收益/市场行情，写 100-180 字操盘点评
- **Ask The Master（问大师）**：交互式问答——用户提问，大师以严格人设 + 真实持仓数据回答；支持 A 股/港股/美股个股识别（实时行情 + 量化估值锚 + Tavily 新闻检索）
- **区间业绩对比**：近1周/1月/3月/6月/全部时间线切换，四位大师净值曲线对比
- **详情页**：10 项统计（夏普/最大回撤/胜率等）、调仓记录（Trade Blotter）、持仓、决策日志
- **油画风肖像**：AI 生成的 9:16 油画风格大师肖像作为入口

## 架构

```
backend/   FastAPI + SQLAlchemy + akshare（沪深300成分股 + 主流ETF）
  app/data        akshare 数据层 + 本地 parquet 缓存
  app/agents      四位大师策略实现（Dalio/Buffett/Soros/Wood）
  app/engine      回测/每日运行引擎 + 调仓执行
  app/llm         LLM 大师点评/问答（OpenAI 兼容接口）
  app/forecast    量化预测引擎
  app/api         dashboard / agent detail / ask 接口
frontend/  Vite + React + TypeScript + Recharts
```

## 快速开始

```bash
# 1. 后端
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/init_db.py         # 建库
python scripts/run_backtest.py --fresh   # 跑历史回测，生成每日 NAV/持仓/决策

# 2. 启动 API（同时托管前端构建产物）
python -m app.main                 # 或 uvicorn app.main:app --port 8000

# 3. 前端（开发模式）
cd ../frontend && npm install && npm run dev

# 或用项目根目录脚本一键启停本地开发环境
cd .. && ./start.sh    # 启动后端(:8000) + 前端(:5173)
./stop.sh              # 全部停止
```

## 每日运行

```bash
# 收盘后定时执行（cron，北京时间 18:30/20:30/22:30 三次实验）
cd backend && .venv/bin/python scripts/run_daily.py

# 手动补跑一段区间（自动从库中最近快照接续）
.venv/bin/python scripts/run_backtest.py --start 2025-01-02 --end 2026-07-30
```

## 当前回测结果（2023-01-03 ~ 2026-07-30，各 1 亿起步）

| Agent | 期末总资产 | 累计收益 | 交易笔数 | 风格契合度 |
|-------|-----------|---------|---------|-----------|
| 🦄 Cathie Wood | ¥131.1M | **+31.1%** | ~103 | 季度调仓，重仓 AI/半导体/电车/创新药 |
| 🦅 Ray Dalio | ¥114.8M | +14.8% | ~19 | 65%债券+15%黄金+10%商品+8%权益，月度再平衡 |
| 🦊 George Soros | ¥102.9M | +2.9% | ~1424 | 动量择时、防御 regime 降仓、趋势未破不退出 |
| 🐡 Warren Buffett | ¥81.8M | -18.2% | ~81 | 月度调仓，高ROE低估值集中持有（2023-24 熊市拖累） |

> 注：2023-2024 为 A 股深度熊市，价值风格显著跑输属正常市场现象；本结果仅供策略研究，不构成投资建议。

## 策略设计要点

- **共用交易标的池**：沪深 300 成分股 + ~30 只主流 ETF（含国债/黄金/商品/行业/宽基）
- **每个 agent 每个交易日决策一次**：输入当日的行情、技术指标与基本面，输出目标仓位
- **执行价**：当日收盘价；A 股 T+1，分红再投资、印花税双边按 1‰ 模拟（卖出侧）
- **风控**：每个 agent 单只票敞口上限 15%、最低现金比例 2%、无交易带宽 3%（抑制噪音调仓）
- **换手节奏**：Dalio/Buffett 月度再平衡、Wood 季度、Soros 每日（择时型）

## LLM 配置

大师点评/问答使用 OpenAI 兼容接口，配置在 `backend/.env`（不入库）：

```
INVEST_LLM_BASE_URL=https://api.kimi.com/coding/v1
INVEST_LLM_API_KEY=<your-key>
INVEST_LLM_MODEL=k3
INVEST_TAVILY_KEY=<tavily-key>     # 实时新闻检索（可选）
```

## 在线 Demo

**https://go.liquora.ai/**

## 技术栈

Python · FastAPI · SQLAlchemy · akshare · SQLite · React · TypeScript · Vite · Recharts · PIL