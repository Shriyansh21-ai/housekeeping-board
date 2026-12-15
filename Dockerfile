# syntax=docker/dockerfile:1
#
# Single-origin image: one service serves the built front end and the /api JSON.
#
#   Stage 1 (node:22-slim)   build the Vite front end -> /fe/dist
#   Stage 2 (python:3.13-slim) install the backend, copy the built dist, run uvicorn
#
# No secret ever enters the image: there is no ARG/ENV carrying a key, and .env is
# excluded by .dockerignore. The LLM key is provided at runtime by the host
# (Render dashboard). With no key the app still boots and routes guest requests to
# staff review.

# ---------- Stage 1: front-end build ----------
FROM node:22-slim AS frontend

WORKDIR /fe

# Copy manifest + lockfile first so `npm ci` is cached until deps change.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

# Then the source, and build. Output lands in /fe/dist (Vite default).
COPY frontend/ ./
RUN npm run build

# ---------- Stage 2: backend runtime ----------
FROM python:3.13-slim AS runtime

# No .pyc writes, unbuffered stdout for prompt logs.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install backend deps first (cached until requirements change).
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Backend source, then the built front end from stage 1.
COPY backend/ ./
COPY --from=frontend /fe/dist ./frontend/dist

# Runtime config. The DB lives on the container's (ephemeral) disk; the dist path
# is explicit because the repo-relative default doesn't hold in this layout.
ENV DATABASE_URL=sqlite:////app/data/housekeeping.db \
    FRONTEND_DIST_DIR=/app/frontend/dist \
    PORT=8000

# Non-root user, with a writable data directory it owns for the SQLite file.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/data \
    && chown -R appuser:appuser /app/data
USER appuser

EXPOSE 8000

# Health check without curl (not in slim): a tiny Python HTTP GET against /api/health.
# A non-2xx (e.g. 503 when the DB is down) raises and exits non-zero -> unhealthy.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os,urllib.request,sys; \
url='http://127.0.0.1:'+os.environ.get('PORT','8000')+'/api/health'; \
sys.exit(0 if urllib.request.urlopen(url, timeout=4).status==200 else 1)"

# Honor $PORT (Render sets it). Single worker: SQLite + in-memory rate limiter.
# --no-access-log disables uvicorn's line; the app emits its own concise access log.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --proxy-headers --forwarded-allow-ips='*' --no-access-log"]
