#!/usr/bin/env bash
# Jalankan backfill historis dari root backend.
set -euo pipefail
cd "$(dirname "$0")/.."
START="${1:-1900-01-01}"
END="${2:-}"
SUMBER="${3:-USGS EMSC ISC}"
if [ -n "$END" ]; then
  python -m app.cli.backfill --start "$START" --end "$END" --sumber $SUMBER
else
  python -m app.cli.backfill --start "$START" --sumber $SUMBER
fi
