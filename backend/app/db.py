"""SQLAlchemy 引擎与会话。"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DB_URL

engine = create_engine(DB_URL, connect_args={"check_same_thread": False}, future=True)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_conn, _):
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL")
    cur.execute("PRAGMA synchronous=NORMAL")
    cur.close()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
Base = declarative_base()


def init_db() -> None:
    """创建所有表 + 轻量列迁移。"""
    import app.models  # noqa: F401  确保模型被注册
    Base.metadata.create_all(bind=engine)
    _migrate()


def _migrate() -> None:
    """SQLite 简易迁移：缺列则 ALTER TABLE 补上。"""
    from sqlalchemy import inspect, text
    insp = inspect(engine)
    want = {"decisions": {"llm_text": "TEXT"},
            "predictions": {"actual_pct": "FLOAT", "hit": "INTEGER"}}
    for table, cols in want.items():
        if table not in insp.get_table_names():
            continue
        existing = {c["name"] for c in insp.get_columns(table)}
        for col, ddl in cols.items():
            if col not in existing:
                with engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}"))


@contextmanager
def get_session() -> Iterator:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()