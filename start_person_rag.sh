#!/usr/bin/env bash
# 启动个人 RAG 服务（后台运行）

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

PID_FILE="$ROOT_DIR/person_rag.pid"
LOG_DIR="$ROOT_DIR/logs"
LOG_FILE="$LOG_DIR/person_rag.log"
VENV_PYTHON="$ROOT_DIR/venv/bin/python"

# 从 .env 读取 HOST / PORT（可选）
HOST="0.0.0.0"
PORT="8000"
if [[ -f "$ROOT_DIR/.env" ]]; then
  # shellcheck disable=SC1091
  set -a
  source <(grep -E '^(HOST|PORT)=' "$ROOT_DIR/.env" | sed 's/\r$//')
  set +a
  HOST="${HOST:-0.0.0.0}"
  PORT="${PORT:-8000}"
fi

if [[ -f "$PID_FILE" ]]; then
  OLD_PID="$(cat "$PID_FILE")"
  if kill -0 "$OLD_PID" 2>/dev/null; then
    echo "服务已在运行 (PID: $OLD_PID)，如需重启请先执行: ./stop_person_rag.sh"
    exit 1
  fi
  rm -f "$PID_FILE"
fi

if [[ ! -x "$VENV_PYTHON" ]]; then
  echo "未找到虚拟环境，请先执行:"
  echo "  python3 -m venv venv && venv/bin/pip install -r requirements.txt"
  exit 1
fi

mkdir -p "$LOG_DIR"

echo "正在启动 person_rag ..."
nohup "$VENV_PYTHON" -m uvicorn app.main:app \
  --host "$HOST" \
  --port "$PORT" \
  >> "$LOG_FILE" 2>&1 &

echo $! > "$PID_FILE"
sleep 1

NEW_PID="$(cat "$PID_FILE")"
if kill -0 "$NEW_PID" 2>/dev/null; then
  echo "启动成功 PID=$NEW_PID"
  echo "访问地址: http://${HOST}:${PORT}/"
  echo "日志文件: $LOG_FILE"
else
  echo "启动失败，请查看日志: $LOG_FILE"
  rm -f "$PID_FILE"
  exit 1
fi
