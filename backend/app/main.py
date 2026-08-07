"""FastAPI 入口：api/main.py -> uvicorn app.main:app"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router

app = FastAPI(title="InvestMasters 投资大师策略对决", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.middleware("http")
async def cache_headers(request, call_next):
    resp = await call_next(request)
    p = request.url.path
    if request.method == "GET" and p.startswith("/api/"):
        resp.headers["Cache-Control"] = "public, max-age=60"
    elif p.startswith("/assets/") or p.startswith("/portraits/"):
        resp.headers["Cache-Control"] = "public, max-age=604800, immutable"
    elif p == "/" or p.endswith((".html", ".svg", ".ico", ".css", ".js", ".png", ".jpg")):
        # 非哈希资源（页面/背景图等）：强制每次回源校验，避免部署后看不到新版
        resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.get("/healthz")
def healthz():
    return {"ok": True}


# 生产模式：若存在前端构建产物则托管（API 路由优先）
_DIST = Path(os.environ.get("INVEST_DIST", Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"))
if _DIST.exists():
    app.mount("/", StaticFiles(directory=str(_DIST), html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)