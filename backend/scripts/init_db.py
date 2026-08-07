import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent))
"""初始化数据库表。"""
from app.db import init_db

if __name__ == "__main__":
    init_db()
    print("✅ 数据库已初始化")