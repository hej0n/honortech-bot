#!/usr/bin/env bash
# Запускает health-сервер на порту $PORT (Render и другие PaaS)
# и бота рядом. Если один процесс падает, контейнер завершается.
set -euo pipefail

PORT="${PORT:-7860}"

uvicorn space_health:app --host 0.0.0.0 --port "$PORT" &
HEALTH_PID=$!

python bot.py &
BOT_PID=$!

trap 'kill "$BOT_PID" "$HEALTH_PID" 2>/dev/null || true' TERM INT

wait -n "$BOT_PID" "$HEALTH_PID"
