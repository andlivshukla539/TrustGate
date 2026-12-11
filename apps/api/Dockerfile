# TrustGate API for a container host (Fly.io, Railway, Render, a VPS).
#
#   docker build -t trustgate-api apps/api
#   docker run --rm -p 8000:8000 -v trustgate-data:/data trustgate-api
#
# Mount a volume at TRUSTGATE_DATA_DIR: the benchmark results, the detection cache
# and llm_calls.jsonl are written there and should outlive the container.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000 \
    TRUSTGATE_DATA_DIR=/data

WORKDIR /app

# PyMuPDF ships its own MuPDF, so no system packages are needed for parsing or
# rendering. Dependencies come first so application edits reuse this layer.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py ./
COPY trustgate ./trustgate

# Run as a non-root user that owns the volume mount point.
RUN useradd --create-home --uid 10001 trustgate \
    && mkdir -p /data \
    && chown -R trustgate:trustgate /data
USER trustgate

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import sys,urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
