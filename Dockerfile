FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/models

WORKDIR /app

COPY requirements.txt .
# Mẹo: dùng CPU-only torch để giảm dung lượng image:
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home --uid 10001 appuser && mkdir -p /models && chown appuser /models

ENV PYTHONPATH=/app:/app/mb_01_api:/app/mb_02_embedding:/app/mb_03_ingestion

COPY alembic.ini .
COPY migrations ./migrations
COPY mb_01_api ./mb_01_api
COPY mb_02_embedding ./mb_02_embedding
COPY training/intent/preprocessing.py ./training/intent/
COPY mb_03_ingestion ./mb_03_ingestion
COPY scripts ./scripts
COPY data ./data

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/v1/chatbot/health').status==200 else 1)"

CMD ["uvicorn", "mb_01_api.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
