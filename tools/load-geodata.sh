#!/usr/bin/env bash
# Siapkan geodata (poligon Indonesia, wilayah, pesisir, zona) & impor titik aman.
set -euo pipefail
cd "$(dirname "$0")/../backend"
python scripts/prepare_geojson.py
python scripts/import_titik_aman.py --file data/geo/titik_aman.geojson || true
echo "Geodata siap."
