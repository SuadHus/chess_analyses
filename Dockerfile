# syntax=docker/dockerfile:1.7

############################
# Stage 1: frontend build  #
############################
FROM node:20-alpine AS fe
WORKDIR /fe
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

############################
# Stage 2: runtime         #
############################
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Stockfish engine.
RUN apt-get update \
 && apt-get install -y --no-install-recommends stockfish ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

COPY backend/ ./backend/
COPY --from=fe /fe/dist ./frontend_dist/

ENV DATA_DIR=/data \
    STOCKFISH_PATH=/usr/games/stockfish \
    FRONTEND_DIST=/app/frontend_dist \
    ENGINE_POOL_SIZE=2 \
    ENGINE_THREADS=2 \
    ENGINE_HASH_MB=128 \
    CORS_ORIGINS='[]'

VOLUME ["/data"]
EXPOSE 8000

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
