#!/bin/bash
# Runs only on first init of an empty campus primary data directory.
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
     -c "CREATE ROLE \"$REPLICATION_USER\" WITH REPLICATION LOGIN PASSWORD '$REPLICATION_PASSWORD';"

echo "Replication role '$REPLICATION_USER' is ready on this campus primary."
