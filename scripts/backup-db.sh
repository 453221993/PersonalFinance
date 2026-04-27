#!/usr/bin/env bash
# Snapshot the SQLite database using the engine's online backup API.
# Safe under WAL — unlike a plain `cp`. Keeps 30 days of dumps.
set -euo pipefail

cd "$(dirname "$0")/.."

TS=$(date +%Y%m%d-%H%M%S)
mkdir -p data/backups

docker compose exec -T app python - <<PY
import sqlite3
src = sqlite3.connect("/data/finance.db")
dst = sqlite3.connect("/data/backups/finance-${TS}.db")
with dst:
    src.backup(dst)
src.close()
dst.close()
PY

find data/backups -name "finance-*.db" -mtime +30 -delete

echo "Backup written: data/backups/finance-${TS}.db"
