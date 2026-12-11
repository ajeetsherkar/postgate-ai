#!/usr/bin/env bash
set -Eeuo pipefail

cd /app

: "${DATABASE_URL:?DATABASE_URL is required}"
: "${REDIS_URL:?REDIS_URL is required}"

echo "========== POSTGATE STARTUP =========="
echo "Running database migrations..."

alembic -c backend/alembic.ini upgrade head

echo "Database migrations completed."

WORKER_PID=""
DISPATCHER_PID=""
API_PID=""

cleanup() {
    trap - EXIT INT TERM

    for pid in "$API_PID" "$DISPATCHER_PID" "$WORKER_PID"; do
        if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null || true
        fi
    done

    for pid in "$API_PID" "$DISPATCHER_PID" "$WORKER_PID"; do
        if [[ -n "$pid" ]]; then
            wait "$pid" 2>/dev/null || true
        fi
    done
}

trap cleanup EXIT INT TERM

echo "Starting RQ worker..."
python -m app.workers.run &
WORKER_PID=$!

echo "Starting publishing dispatcher..."
python -m app.workers.dispatcher &
DISPATCHER_PID=$!

echo "Starting FastAPI..."
uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" &
API_PID=$!

echo "All PostGate processes started."
echo "Worker PID: $WORKER_PID"
echo "Dispatcher PID: $DISPATCHER_PID"
echo "API PID: $API_PID"

set +e
wait -n "$WORKER_PID" "$DISPATCHER_PID" "$API_PID"
EXIT_CODE=$?
set -e

echo "A PostGate process exited. Shutting down remaining processes."
exit "$EXIT_CODE"
