#!/bin/bash
# Entrypoint for a campus replica container.
# On first start: clones the primary with pg_basebackup, then starts as a hot standby.
set -e

PGDATA="${PGDATA:-/var/lib/postgresql/data}"
PRIMARY_HOST="${PRIMARY_HOST:?PRIMARY_HOST is required}"
PRIMARY_PORT="${PRIMARY_PORT:-5432}"
REPLICATION_USER="${REPLICATION_USER:?REPLICATION_USER is required}"
REPLICATION_PASSWORD="${REPLICATION_PASSWORD:?REPLICATION_PASSWORD is required}"

if [ ! -s "$PGDATA/PG_VERSION" ]; then
  echo "[replica] Data directory empty - cloning $PRIMARY_HOST:$PRIMARY_PORT ..."
  rm -rf "${PGDATA:?}"/*
  export PGPASSWORD="$REPLICATION_PASSWORD"
  until pg_basebackup -h "$PRIMARY_HOST" -p "$PRIMARY_PORT" \
        -U "$REPLICATION_USER" -D "$PGDATA" -X stream -c fast -R -w; do
    echo "[replica] Primary not ready yet, retrying in 3s..."
    rm -rf "${PGDATA:?}"/*
    sleep 3
  done
  unset PGPASSWORD
  chmod 700 "$PGDATA"
  echo "[replica] Base backup complete."
fi

echo "[replica] Starting PostgreSQL as hot standby."
exec docker-entrypoint.sh postgres
