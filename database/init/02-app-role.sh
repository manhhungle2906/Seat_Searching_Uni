#!/bin/bash
# Creates the application role used by the FastAPI backend on each campus primary.
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
     -c "CREATE ROLE \"$APP_DB_USER\" WITH LOGIN PASSWORD '$APP_DB_PASSWORD';" \
     -c "GRANT ALL PRIVILEGES ON DATABASE \"$POSTGRES_DB\" TO \"$APP_DB_USER\";"

echo "Application role '$APP_DB_USER' is ready."
