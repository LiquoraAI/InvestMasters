"""回填 LLM 大师点评：为最近 N 个交易日的决策记录生成 llm_text。

用法：
  INVEST_LLM_API_KEY=xxx python scripts/backfill_commentary.py --days 10
"""
from __future__ import annotations

import argparse
import logging
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent))

from app.config import INITIAL_CAPITAL
from app.db import get_session, init_db
from app.llm import generate_commentary, is_configured
from app.models import Asset, Decision, NavSnapshot, Order, PositionSnapshot
from app.engine.backtest import default_agents

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("backfill_commentary")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=10)
    args = p.parse_args()

    if not is_configured():
        raise SystemExit("未配置 INVEST_LLM_API_KEY")

    init_db()
    agents = {a.id: a for a in default_agents()}

    with get_session() as db:
        names = {a.code: a.name for a in db.query(Asset).all()}
        for aid, agent in agents.items():
            rows = (db.query(Decision).filter(Decision.agent_id == aid)
                    .order_by(Decision.trade_date.desc()).limit(args.days).all())
            for dec in reversed(rows):
                if dec.llm_text:
                    continue
                day = dec.trade_date
                nav = (db.query(NavSnapshot)
                       .filter(NavSnapshot.agent_id == aid, NavSnapshot.trade_date == day).first())
                orders = (db.query(Order)
                          .filter(Order.agent_id == aid, Order.trade_date == day).all())
                poss = (db.query(PositionSnapshot)
                        .filter(PositionSnapshot.agent_id == aid, PositionSnapshot.trade_date == day).all())
                daily_ret = nav.daily_return if nav else 0.0
                ctx = {
                    "date": str(day),
                    "total_value": nav.total_value if nav else INITIAL_CAPITAL,
                    "daily_return": daily_ret,
                    "cum_return": (nav.total_value / INITIAL_CAPITAL - 1) if nav else 0.0,
                    "cash_ratio": dec.cash_ratio,
                    "hs300_chg": None,
                    "orders": [{"side": o.side, "name": names.get(o.code, o.code),
                                "shares": o.shares, "price": o.price, "value": o.value} for o in orders],
                    "holdings": [{"name": names.get(p.code, p.code), "weight": p.weight}
                                 for p in sorted(poss, key=lambda x: -x.value)[:6]],
                    "rule_summary": dec.summary,
                }
                text = generate_commentary(aid, agent.name, ctx)
                if text:
                    dec.llm_text = text
                    log.info("%s %s -> %s", aid, day, text[:40])
            db.commit()
    log.info("✅ 回填完成")


if __name__ == "__main__":
    main()