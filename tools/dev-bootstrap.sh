#!/usr/bin/env bash
# Bootstrap lingkungan dev: venv, deps, env, migrasi, seed.
set -euo pipefail
cd "$(dirname "$0")/.."

[ -f .env ] || { cp .env.example .env; echo "Membuat .env dari .env.example"; }

python -m venv .venv 2>/dev/null || true
source .venv/bin/activate 2>/dev/null || true

cd backend
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

cd ..
python backend/scripts/prepare_geojson.py 2>/dev/null || (cd backend && python scripts/prepare_geojson.py)

cd backend
alembic upgrade head || echo "Gunakan create_all via dev server bila tanpa PostGIS"
python -m app.cli.seed
echo "Bootstrap selesai. Jalankan: make dev"
