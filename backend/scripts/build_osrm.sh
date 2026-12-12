#!/usr/bin/env bash
# Wrapper untuk membangun data OSRM Indonesia.
set -euo pipefail
cd "$(dirname "$0")/../../infra/osrm"
bash build.sh indonesia "${1:-car}"
