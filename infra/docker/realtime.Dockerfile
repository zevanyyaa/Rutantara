# Dockerfile gateway realtime (WS/SSE) Rutantara
FROM python:3.11-slim AS base

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev curl && rm -rf /var/lib/apt/lists/*

COPY backend/requirements/ ./backend/requirements/
RUN pip install --upgrade pip && pip install -r backend/requirements/prod.txt

COPY backend/ ./backend/
COPY frontend/ ./frontend/

WORKDIR /app/backend
ENV PYTHONPATH=/app/backend
EXPOSE 8000

CMD ["python", "-m", "app.realtime"]
