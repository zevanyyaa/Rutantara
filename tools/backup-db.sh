#!/usr/bin/env bash
# Nightly consistent copies of the app DB and the MAGMA archive to vm-database.
# The MAGMA archive cannot be downloaded again if the API key is revoked.
# Uses SQLite's online backup, so it is safe while the app and workers write. Keeps 14 days there.
set -euo pipefail
cd "$(dirname "$0")/../backend"
DEST_HOST="${BACKUP_HOST:-db}"
DEST_DIR="${BACKUP_DIR:-backups/rutantara}"
day=$(date +%F)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for db in rutantara.db data/magma.sqlite3; do
  ../.venv/bin/python -c 'import sqlite3, sys
src = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
dst = sqlite3.connect(sys.argv[2])
src.backup(dst)
assert dst.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
dst.close()' "$db" "$tmp/$(basename "$db")"
done
gzip "$tmp"/*
ssh -o BatchMode=yes "$DEST_HOST" "mkdir -p '$DEST_DIR/$day'"
scp -q -o BatchMode=yes "$tmp"/*.gz "$DEST_HOST:$DEST_DIR/$day/"
ssh -o BatchMode=yes "$DEST_HOST" "cd '$DEST_DIR' && ls -1d 20??-??-?? | head -n -14 | xargs -r rm -rf; du -sh '$day'"
