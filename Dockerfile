# =============================================================================
# Stage 1: Builder — Compila e instala dependencias en un entorno virtual aislado
# =============================================================================
FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# =============================================================================
# Stage 2: Runtime — Imagen mínima de producción sin privilegios de root
# =============================================================================
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    PATH="/opt/venv/bin:$PATH" \
    PORT=8000 \
    TAXITECH_STORAGE=sql \
    TAXITECH_CONFIG_PATH=/app/config/config.json \
    TAXITECH_DATA_DIR=/app/data \
    TAXITECH_LOG_DIR=/app/logs

WORKDIR /app

RUN groupadd --system --gid 1000 taxitech \
    && useradd --system --uid 1000 --gid taxitech --create-home --home-dir /home/taxitech taxitech

COPY --from=builder /opt/venv /opt/venv

COPY src/ /app/src/
COPY config/ /app/config/
COPY taximeter.py /app/taximeter.py
COPY app.py /app/app.py

RUN mkdir -p /app/data /app/logs \
    && chown -R taxitech:taxitech /app

USER taxitech

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, sys, urllib.request; port = os.getenv('PORT', '8000'); r = urllib.request.urlopen(f'http://127.0.0.1:{port}/api/v1/health', timeout=3); sys.exit(0 if r.status == 200 else 1)"

CMD ["sh", "-c", "uvicorn taxitech.interfaces.api.app:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]
