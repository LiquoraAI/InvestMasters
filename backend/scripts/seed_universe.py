import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent))
"""拉取沪深300成分股并落库 Asset 表（is_hs300=1），顺带预热 HS300 缓存。"""
from __future__ import annotations

from app.data import akshare_client as akc
from app.data.universe import get_full_universe
from app.db import get_session, init_db
from app.models import Asset


def main() -> None:
    init_db()
    cons = akc.fetch_hs300_constituents()
    print(f"沪深300成分: {len(cons)} 只")

    uni = get_full_universe()
    print(f"交易标的池: {len(uni)} 只（含 {uni['asset_type'].value_counts().get('etf', 0)} 只ETF）")

    hs300_codes = set(cons["code"].astype(str).str.zfill(6)) if not cons.empty else set()
    with get_session() as db:
        for _, r in uni.iterrows():
            code = str(r["code"]).zfill(6)
            row = db.get(Asset, code)
            is_hs300 = 1 if code in hs300_codes else (1 if r.get("is_hs300") else 0)
            if row is None:
                row = Asset(code=code, name=r["name"], asset_type=r["asset_type"],
                            sector=r.get("sector"), theme=r.get("theme"), is_hs300=is_hs300)
                db.add(row)
            else:
                row.name = r["name"]; row.asset_type = r["asset_type"]
                row.sector = r.get("sector"); row.theme = r.get("theme")
                row.is_hs300 = is_hs300
        db.commit()
    print("✅ Universe 已落库")


if __name__ == "__main__":
    main()