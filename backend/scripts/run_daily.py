"""每日运行：收盘后执行一次，生成当日四位大师的策略决策与快照。

cron 建议（收盘后）：
  30 16 * * 1-5  cd backend && .venv/bin/python scripts/run_daily.py >> /tmp/inves_daily.log 2>&1
"""
from __future__ import annotations

import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent))

import logging
from datetime import datetime

from app.engine.backtest import BacktestEngine, default_agents

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("run_daily")


def main() -> None:
    engine = BacktestEngine(default_agents())
    # 以今天为唯一交易日；若行情源尚未发布今日日线（收盘数据通常 17:00-18:00 才有），
    # 自动回退到最近一个有数据的交易日（最多回退 5 天，节假日安全）
    res = None
    for back in range(5):
        from datetime import timedelta
        d = (datetime.now() - timedelta(days=back)).strftime("%Y-%m-%d")
        try:
            res = engine.run(d, d, llm=True)
            break
        except RuntimeError as e:
            log.warning("%s 无可用交易日，回退前一天: %s", d, e)
    if res is None:
        raise SystemExit("连续 5 天无行情数据，放弃")
    for aid, rows in res.items():
        if rows:
            r = rows[-1]
            log.info("%s  %s  total=%.0f  daily=%.4f%%", aid, r["date"], r["total_value"], r["daily_return"] * 100)

    # ---- 大师量化预测：先验证到期预测，再生成新预测 ----
    try:
        from app import forecast
        from app.data import akshare_client as akc
        run_day = max(r["date"] for rows in res.values() for r in rows) if any(res.values()) else None
        for aid, agent in engine.agents.items():
            code, name = forecast.SUBJECT[aid]
            df = akc.fetch_daily(code, "20190101", datetime.now().strftime("%Y%m%d"), is_etf=True)
            if df.empty:
                continue
            close = df.set_index("date")["close"]
            n_scored = forecast.score_matured(close)
            if n_scored:
                log.info("%s 验证了 %d 条到期预测", aid, n_scored)
            # 复用：当日已有预测则跳过（一天多次运行时省 LLM 调用）
            latest = forecast.latest_prediction(aid)
            if latest is not None and run_day is not None and str(latest.trade_date) == str(run_day):
                continue
            pred = forecast.generate_prediction(aid, agent.name, name, close)
            if pred and run_day:
                forecast.save_prediction(aid, run_day, pred)
                log.info("%s 预测 %s 未来%d日 %s %.1f%% (p=%.0f%%)", aid, name,
                         forecast.HORIZON, pred["direction"], pred["target_pct"], pred["probability"])
    except Exception as e:
        log.warning("预测流程失败（不影响主流程）: %s", e)


if __name__ == "__main__":
    main()