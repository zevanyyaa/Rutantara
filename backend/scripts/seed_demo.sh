#!/usr/bin/env bash
# Seed data demo.
set -euo pipefail
cd "$(dirname "$0")/.."
python -m app.cli.seed
