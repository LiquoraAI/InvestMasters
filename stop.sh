#!/bin/bash
# InvestMasters 本地开发环境停止（按端口清理，含残留进程）
cd "$(dirname "$0")"

for port in 8000 5173; do
  pids=$(lsof -ti:$port 2>/dev/null)
  if [ -n "$pids" ]; then
    kill $pids 2>/dev/null
    sleep 1
    pids2=$(lsof -ti:$port 2>/dev/null)
    [ -n "$pids2" ] && kill -9 $pids2 2>/dev/null
    echo "端口 $port 已释放"
  else
    echo "端口 $port 无进程"
  fi
done

rm -f logs/backend.pid logs/frontend.pid
echo "done"