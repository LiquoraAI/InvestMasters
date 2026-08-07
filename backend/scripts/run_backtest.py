"""运行历史回测。默认按 config.BACKTEST_START ~ config.BACKTEST_END。

用法：
  python scripts/run_backtest.py --start 2023-01-03 --end 2024-12-31 [--fresh]
"""
from __future__ import annotations

import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent))

import argparse
import logging

from app.config import BACKTEST_END, BACKTEST_START
from app.db import get_session, init_db
from app.engine.backtest import BacktestEngine, default_agents
from app.models import Decision, NavSnapshot, Order, PositionSnapshot

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("run_backtest")


def wipe_all() -> None:
    init_db()
    with get_session() as db:
        for m in (Order, PositionSnapshot, NavSnapshot, Decision):
            db.query(m).delete()
        db.commit()
    log.info("已清空历史回测数据")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--start", default=BACKTEST_START)
    p.add_argument("--end", default=BACKTEST_END)
    p.add_argument("--fresh", action="store_true", help="清空历史后重跑")
    args = p.parse_args()

    if args.fresh:
        wipe_all()

    engine = BacktestEngine(default_agents())
    res = engine.run(args.start, args.end)

    print("\n====== 回测完成 ======")
    for aid, rows in res.items():
        if not rows:
            continue
        tv0 = rows[0]["total_value"]
        tvN = rows[-1]["total_value"]
        print(f"{aid:8s}  期初 {tv0:>13,.0f} -> 期末 {tvN:>13,.0f}  累计 {(tvN/tv0-1)*100:+.2f}%  共 {len(rows)} 个交易日")


if __name__ == "__main__":
    main()