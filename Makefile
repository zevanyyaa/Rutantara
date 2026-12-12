# Rutantara Makefile
# Gunakan dari root repositori. Di Windows pakai `make` via Git Bash/WSL atau
# jalankan perintah Python langsung.

SHELL := /bin/bash
BACKEND := backend
PY := python

.PHONY: help install install-dev lint format test test-unit test-integration \
	migrate revision seed backfill dev api worker scheduler realtime \
	create-admin simulasi docker-up docker-down frontend-build clean

help:
	@echo "Target tersedia:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install dependensi produksi
	cd $(BACKEND) && $(PY) -m pip install -e .

install-dev: ## Install dependensi dev
	cd $(BACKEND) && $(PY) -m pip install -e ".[dev]"

lint: ## Jalankan linter
	cd $(BACKEND) && ruff check app tests

format: ## Format kode
	cd $(BACKEND) && black app tests && ruff check --fix app tests

test: test-unit test-integration ## Jalankan semua test (kecuali e2e berat)

test-unit: ## Test unit
	cd $(BACKEND) && $(PY) -m pytest tests/unit -q

test-integration: ## Test integrasi
	cd $(BACKEND) && $(PY) -m pytest tests/integration -q

migrate: ## Jalankan migrasi DB
	cd $(BACKEND) && alembic upgrade head

revision: ## Buat migrasi baru (m="pesan")
	cd $(BACKEND) && alembic revision --autogenerate -m "$(m)"

seed: ## Seed data demo
	cd $(BACKEND) && $(PY) -m app.cli.seed

backfill: ## Backfill historis (default 2000-01-01 s/d sekarang)
	cd $(BACKEND) && $(PY) -m app.cli.backfill --start $(or $(start),2000-01-01)

dev: ## Jalankan API dev
	cd $(BACKEND) && uvicorn app.main:app --reload --port 8000

api: ## Jalankan API
	cd $(BACKEND) && uvicorn app.main:app --host 0.0.0.0 --port 8000

worker: ## Jalankan worker ARQ
	cd $(BACKEND) && $(PY) -m app.worker

scheduler: ## Jalankan scheduler
	cd $(BACKEND) && $(PY) -m app.scheduler

realtime: ## Jalankan gateway realtime (WebSocket/SSE)
	cd $(BACKEND) && $(PY) -m app.realtime

create-admin: ## Buat akun admin (email=...)
	cd $(BACKEND) && $(PY) -m app.cli.create_admin $(email)

simulasi: ## Jalankan simulasi bencana
	cd $(BACKEND) && $(PY) -m app.cli.simulate

frontend-build: ## Build CSS Tailwind
	npx tailwindcss -i frontend/shared/css/app.css -o frontend/shared/css/app.build.css --minify

docker-up: ## Jalankan stack dev
	docker compose -f infra/compose/docker-compose.yml up -d --build

docker-down: ## Hentikan stack dev
	docker compose -f infra/compose/docker-compose.yml down

clean: ## Bersihkan artefak
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	rm -rf $(BACKEND)/.pytest_cache $(BACKEND)/.ruff_cache
