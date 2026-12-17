.PHONY: seed install dev up down logs migrate migrate-check purge ingest-full ingest-inc ingest-verify eval test lint

install:      ; pip install -r requirements-dev.txt
dev: 		  ; PYTHONPATH=.:mb_01_api:mb_02_embedding:mb_03_ingestion uvicorn mb_01_api.app.main:app --reload --port 8000
up:           ; docker compose up -d --build
down:         ; docker compose down
logs:         ; docker compose logs -f chatbot
migrate:      ; alembic upgrade head
migrate-check: ; alembic check
purge:        ; python -m scripts.purge_history
ingest-full:  ; python -m mb_03_ingestion.app.ingestion.cli full
ingest-inc:   ; python -m mb_03_ingestion.app.ingestion.cli incremental
ingest-verify: ; python -m mb_03_ingestion.app.ingestion.cli verify
eval:         ; python -m mb_02_embedding.eval.run_eval --mode intent
seed:         ; python -m scripts.seed_faq
test:         ; PYTHONPATH=.:mb_01_api:mb_02_embedding:mb_03_ingestion pytest -m "not integration"
lint:         ; ruff check . && ruff format --check . && mypy mb_01_api/app mb_02_embedding/app mb_03_ingestion/app
