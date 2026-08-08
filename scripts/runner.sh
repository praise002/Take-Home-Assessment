#!/bin/bash

set -e  # exit immediately if any command fails

echo "Applying Alembic migrations..."
alembic upgrade head

RUN_PORT="${PORT:-8000}"

echo "Starting FastAPI server..."
exec gunicorn src.main:app \
    --workers ${WEB_CONCURRENCY:-4} \
    --worker-class uvicorn.workers.UvicornWorker \
    --timeout 120 \
    --graceful-timeout 30 \
    --keep-alive 5 \
    --max-requests 1000 \
    --max-requests-jitter 50 \
    --bind "[::]:$RUN_PORT"