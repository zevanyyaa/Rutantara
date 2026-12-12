#!/usr/bin/env bash
# Ekspor skema OpenAPI ke docs/api/openapi.json
set -euo pipefail
cd "$(dirname "$0")/../backend"
python - <<'PY'
import json
from app.main import app
schema = app.openapi()
with open("../docs/api/openapi.json", "w", encoding="utf-8") as f:
    json.dump(schema, f, ensure_ascii=False, indent=2)
print("OpenAPI ditulis ke docs/api/openapi.json")
PY
