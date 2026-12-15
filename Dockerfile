FROM python:3.13-slim

LABEL org.opencontainers.image.title="MarketPulse Analytics"
LABEL org.opencontainers.image.version="1.1.0"
LABEL org.opencontainers.image.source="https://github.com/mrs-bread/MarketPulse-Analytics"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8080 \
    TZ=Europe/Moscow

WORKDIR /app

COPY requirements.txt .

RUN python -m pip install --no-cache-dir -r requirements.txt

RUN groupadd --system marketpulse \
    && useradd --system --gid marketpulse \
       --create-home marketpulse

COPY --chown=marketpulse:marketpulse . .

RUN mkdir -p \
    data/raw \
    data/normalized \
    data/internal \
    data/reports \
    data/logs \
    && chown -R marketpulse:marketpulse /app

USER marketpulse

EXPOSE 8080

CMD ["sh", "-c", "exec python -m uvicorn web.ui:app --host 0.0.0.0 --port ${PORT:-8080}"]
