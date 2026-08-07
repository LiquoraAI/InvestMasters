#!/bin/bash
# InvestMasters 本地开发环境启动（后端 :8000 + 前端 :5173）
cd "$(dirname "$0")"
ROOT=$(pwd)
mkdir -p logs

if lsof -ti:8000 >/dev/null 2>&1; then
  echo "后端已在运行 (:8000)"
else
  cd "$ROOT/backend"
  nohup .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > "$ROOT/logs/backend.log" 2>&1 &
  echo $! > "$ROOT/logs/backend.pid"
  disown
  cd "$ROOT"
  echo "后端已启动 (pid $(cat logs/backend.pid)) -> http://127.0.0.1:8000"
fi

if lsof -ti:5173 >/dev/null 2>&1; then
  echo "前端已在运行 (:5173)"
else
  cd "$ROOT/frontend"
  nohup npm run dev > "$ROOT/logs/frontend.log" 2>&1 &
  echo $! > "$ROOT/logs/frontend.pid"
  disown
  cd "$ROOT"
  echo "前端已启动 (pid $(cat logs/frontend.pid)) -> http://localhost:5173"
fi

sleep 4
curl -s -m 5 -o /dev/null -w "后端健康检查: %{http_code}\n" http://127.0.0.1:8000/healthz || echo "后端未就绪，看 logs/backend.log"
curl -s -m 5 -o /dev/null -w "前端健康检查: %{http_code}\n" http://localhost:5173/ || echo "前端未就绪，看 logs/frontend.log"