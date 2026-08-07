"""修正历史 daily_return：日收益 = 当日总资产 / 前一日总资产 - 1。
在引擎 bug 修复后，对存量数据做一次重算，无需重跑回测。
"""
from __future__ import annotations

import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent))

from app.db import get_session, init_db
from app.models import NavSnapshot


def main() -> None:
    init_db()
    with get_session() as db:
        agent_ids = [r[0] for r in db.query(NavSnapshot.agent_id).distinct().all()]
        for aid in agent_ids:
            rows = (db.query(NavSnapshot).filter(NavSnapshot.agent_id == aid)
                    .order_by(NavSnapshot.trade_date).all())
            prev = None
            for r in rows:
                if prev is None:
                    # 首日：反推期初
                    base = r.total_value / (1 + (r.daily_return or 0.0))
                    r.daily_return = r.total_value / base - 1.0 if base > 0 else 0.0
                else:
                    r.daily_return = r.total_value / prev - 1.0 if prev > 0 else 0.0
                prev = r.total_value
            print(f"{aid}: {len(rows)} 行已重算")
        db.commit()
    print("✅ daily_return 重算完成")


if __name__ == "__main__":
    main()