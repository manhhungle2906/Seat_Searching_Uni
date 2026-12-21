#!/bin/bash
# Verifies that all three campus primaries stream WAL to their replicas,
# then proves it by inserting a row on each primary and waiting for it to appear on the replica.
set -u
FAILED=0
CAMPUSES=(helsinki tampere turku)

for c in "${CAMPUSES[@]}"; do
  echo "=== $c ==="
  state=$(docker exec "db-$c-primary" psql -U postgres -tAc \
    "select coalesce(max(state),'none') from pg_stat_replication;")
  sync=$(docker exec "db-$c-primary" psql -U postgres -tAc \
    "select coalesce(max(sync_state),'none') from pg_stat_replication;")
  rec=$(docker exec "db-$c-replica" psql -U postgres -tAc "select pg_is_in_recovery();")
  echo "  primary -> replica state=$state sync=$sync replica_in_recovery=$rec"
  if [ "$state" != "streaming" ] || [ "$sync" != "async" ] || [ "$rec" != "t" ]; then
    echo "  FAIL: replication not healthy"; FAILED=1; continue
  fi

  marker="replication_probe_${c}_$(date +%s)"
  docker exec "db-$c-primary" psql -U postgres -d "campus_$c" -qc \
    "create table if not exists replication_probe(id text primary key, created_at timestamptz default now());
     insert into replication_probe(id) values ('$marker');" || { echo "  FAIL: insert"; FAILED=1; continue; }

  ok=0
  for i in $(seq 1 20); do
    found=$(docker exec "db-$c-replica" psql -U postgres -d "campus_$c" -tAc \
      "select count(*) from replication_probe where id='$marker';" 2>/dev/null)
    if [ "$found" = "1" ]; then ok=1; break; fi
    sleep 0.5
  done
  if [ "$ok" = "1" ]; then
    echo "  OK: row '$marker' replicated to replica"
  else
    echo "  FAIL: row '$marker' did not reach replica"; FAILED=1
  fi
done

exit $FAILED
