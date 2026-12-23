#!/bin/bash
# Applies the SQL migrations to the shared auth DB and to all three campus primaries.
set -euo pipefail
cd "$(dirname "$0")/.."
SUPER="${POSTGRES_SUPERUSER:-postgres}"

run() { # container database file
  docker exec -i "$1" psql -U "$SUPER" -d "$2" -v ON_ERROR_STOP=1 < "$3"
}

echo "== auth database =="
docker exec db-shared-auth psql -U "$SUPER" -d campusreserve_auth -c \
  "DO \$\$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='campusreserve') THEN CREATE ROLE campusreserve LOGIN PASSWORD '1e68b1c2c67fc9f2aefcc38b26160f01'; END IF; END \$\$;"
run db-shared-auth campusreserve_auth database/migrations/0001_auth_schema.sql

for c in helsinki tampere turku aalto jyvaskyla oulu lappeenranta vaasa joensuu rovaniemi; do
  echo "== campus_$c =="
  run "db-$c-primary" "campus_$c" database/migrations/0002_campus_schema.sql
  run "db-$c-primary" "campus_$c" database/migrations/0003_demo_probes.sql
  run "db-$c-primary" "campus_$c" database/migrations/0004_attendees.sql
  # grant the app role access to the new tables
  docker exec "db-$c-primary" psql -U "$SUPER" -d "campus_$c" -c \
    "DO \$\$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='campusreserve') THEN CREATE ROLE campusreserve LOGIN PASSWORD '1e68b1c2c67fc9f2aefcc38b26160f01'; END IF; END \$\$;
     GRANT ALL ON ALL TABLES IN SCHEMA public TO campusreserve;
     GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO campusreserve;"
done

docker exec db-shared-auth psql -U "$SUPER" -d campusreserve_auth -c \
  "GRANT ALL ON ALL TABLES IN SCHEMA public TO campusreserve;
   GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO campusreserve;"

echo "Migrations applied. Waiting for replication to catch up..."
sleep 2
for c in helsinki tampere turku; do
  echo -n "campus_$c replica tables: "
  docker exec "db-$c-replica" psql -U "$SUPER" -d "campus_$c" -tAc \
    "select count(*) from information_schema.tables where table_schema='public';"
done
echo "Ten campus databases migrated."
