# =============================================================================
# Auto-Healing Kubernetes Infrastructure — Dockerfile
# Author: Vishnu Raj
# =============================================================================

FROM python:3.11-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv && \
    /opt/venv/bin/pip install --upgrade pip --quiet && \
    /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim AS runtime
LABEL maintainer="Vishnu Raj <rajvishnu693@gmail.com>"

RUN useradd --create-home --uid 1001 healer && \
    mkdir -p /var/log && chown healer:healer /var/log

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY healer/src/ .

ENV PATH="/opt/venv/bin:$PATH" \
    HEAL_INTERVAL="30"         \
    DRY_RUN="false"            \
    CRASH_RESTART_THRESHOLD="3" \
    CPU_THRESHOLD_PERCENT="80.0"

USER healer
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/metrics')"

CMD ["python", "main.py"]
