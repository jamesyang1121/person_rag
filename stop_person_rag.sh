#!/usr/bin/env bash
# 停止个人 RAG 服务

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$ROOT_DIR/person_rag.pid"

PORT="8000"
if [[ -f "$ROOT_DIR/.env" ]]; then
  # shellcheck disable=SC1091
  set -a
  source <(grep -E '^PORT=' "$ROOT_DIR/.env" | sed 's/\r$//')
  set +a
  PORT="${PORT:-8000}"
fi

stop_pid() {
  local pid="$1"
  if kill -0 "$pid" 2>/dev/null; then
    echo "正在停止进程 PID=$pid ..."
    kill "$pid"
    for _ in $(seq 1 10); do
      if ! kill -0 "$pid" 2>/dev/null; then
        echo "已停止 PID=$pid"
        return 0
      fi
      sleep 0.5
    done
    echo "进程未响应，强制终止 ..."
    kill -9 "$pid" 2>/dev/null || true
    echo "已强制停止 PID=$pid"
  else
    echo "进程不存在 (PID=$pid)"
  fi
}

if [[ -f "$PID_FILE" ]]; then
  PID="$(cat "$PID_FILE")"
  stop_pid "$PID"
  rm -f "$PID_FILE"
  exit 0
fi

# PID 文件不存在时，尝试按端口查找
if command -v lsof >/dev/null 2>&1; then
  PIDS="$(lsof -ti tcp:"$PORT" -sTCP:LISTEN 2>/dev/null || true)"
elif command -v fuser >/dev/null 2>&1; then
  PIDS="$(fuser "$PORT/tcp" 2>/dev/null | tr -s ' ' '\n' || true)"
else
  PIDS=""
fi

if [[ -n "$PIDS" ]]; then
  echo "未找到 PID 文件，按端口 $PORT 查找进程 ..."
  for pid in $PIDS; do
    stop_pid "$pid"
  done
  exit 0
fi

echo "未找到运行中的 person_rag 服务"
