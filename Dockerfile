FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/models

WORKDIR /app

COPY requirements.txt .
ARG INSTALL_MODELS=true
ARG EMBEDDING_MODEL=BAAI/bge-m3
RUN --mount=type=cache,target=/root/.cache/pip \
    if [ "$INSTALL_MODELS" = true ]; then \
      case "$EMBEDDING_MODEL" in *bge-m3*) cp requirements.txt /tmp/runtime.txt ;; \
        *) grep -v '^FlagEmbedding' requirements.txt > /tmp/runtime.txt ;; esac && \
      pip install torch --index-url https://download.pytorch.org/whl/cpu && \
      pip install -r /tmp/runtime.txt; \
    else \
      grep -vE '^(sentence-transformers|transformers|FlagEmbedding)' requirements.txt > /tmp/runtime.txt && \
      pip install -r /tmp/runtime.txt; \
    fi

RUN useradd --create-home --uid 10001 appuser && mkdir -p /models && chown appuser /models

ENV PYTHONPATH=/app

COPY alembic.ini .
COPY migrations ./migrations
COPY mb_01_api/app ./mb_01_api/app
COPY mb_02_embedding ./mb_02_embedding
COPY training/intent/preprocessing.py ./training/intent/
COPY mb_03_ingestion ./mb_03_ingestion
COPY scripts ./scripts
COPY data ./data

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/v1/chatbot/health/ready').status==200 else 1)"

CMD ["uvicorn", "mb_01_api.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
