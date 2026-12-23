#!/usr/bin/env bash
# Collects reproducible evidence for the claims in README/ARCHITECTURE:
# the 14 database containers, the pytest suite, the API e2e checks, the
# concurrency race and WAL replication. Writes evidence/RUN.md.
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=evidence/RUN.md
mkdir -p evidence
API_BASE=${API_BASE:-http://127.0.0.1:8100}
export API_BASE

{
  echo "# Verified run"
  echo
  echo "Generated: $(date -u '+%Y-%m-%d %H:%M:%S UTC') on $(uname -s)"
  echo

  echo "## 1. Database instances"
  echo '```'
  docker ps --filter name=db- --format '{{.Names}}\t{{.Status}}' | sort
  echo "containers: $(docker ps --filter name=db- -q | wc -l | tr -d ' ')"
  echo "distinct system_identifiers:"
  for c in $(docker ps --filter name=db- --format '{{.Names}}' | sort); do
    printf '  %-24s %s\n' "$c" "$(docker exec "$c" psql -U postgres -tAc 'select system_identifier from pg_control_system()' 2>/dev/null | tr -d ' ')"
  done
  echo '```'
  echo

  echo "## 2. Automated tests (pytest)"
  echo '```'
  (cd backend && .venv/bin/pytest -q 2>&1 | tail -3)
  echo '```'
  echo

  echo "## 3. API end-to-end checks"
  echo '```'
  python3 scripts/api-e2e.py 2>&1 | tail -4
  echo '```'
  echo

  echo "## 4. Concurrency race (same room, same slot, 6 parallel bookings)"
  echo '```'
  python3 scripts/api-concurrency.py 2>&1 | tail -2
  echo '```'
  echo

  echo "## 5. WAL replication"
  echo '```'
  ./scripts/verify-replication.sh 2>&1 | tail -6
  echo '```'
} > "$OUT"

echo "Wrote $OUT"
