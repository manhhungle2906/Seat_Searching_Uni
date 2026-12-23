# Verified run

Generated: 2026-12-23 10:45:22 UTC on Darwin

## 1. Database instances
```
db-aalto-primary	Up 2 days (healthy)
db-helsinki-primary	Up 2 days (healthy)
db-helsinki-replica	Up 2 days (healthy)
db-joensuu-primary	Up 2 days (healthy)
db-jyvaskyla-primary	Up 2 days (healthy)
db-lappeenranta-primary	Up 2 days (healthy)
db-oulu-primary	Up 2 days (healthy)
db-rovaniemi-primary	Up 2 days (healthy)
db-shared-auth	Up 2 days (healthy)
db-tampere-primary	Up 2 days (healthy)
db-tampere-replica	Up 2 days (healthy)
db-turku-primary	Up 2 days (healthy)
db-turku-replica	Up 2 days (healthy)
db-vaasa-primary	Up 2 days (healthy)
containers: 14
distinct system_identifiers:
  db-aalto-primary         7721480558026002470
  db-helsinki-primary      7720980054062075942
  db-helsinki-replica      7720980054062075942
  db-joensuu-primary       7721480559781163046
  db-jyvaskyla-primary     7721480557121519654
  db-lappeenranta-primary  7721480563760980006
  db-oulu-primary          7721480566125768742
  db-rovaniemi-primary     7721480561742921765
  db-shared-auth           7720980047798104102
  db-tampere-primary       7720980049360441382
  db-tampere-replica       7720980049360441382
  db-turku-primary         7720980051714211878
  db-turku-replica         7720980051714211878
  db-vaasa-primary         7721480555596972070
```

## 2. Automated tests (pytest)
```

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
32 passed, 1 warning in 5.25s
```

## 3. API end-to-end checks
```
PASS replication status streaming for every replicated campus  [{'campus': 'Helsinki Campus', 'key': 'helsinki', 'replicated': True, 'primary': 'up', 'replica': 'up (in recovery)', 'state': 'streaming', 'sync_state': 'async', 'replay_lag_seconds': 0.000435}, {'ca
PASS ten campus database instances reported

ALL PASSED
```

## 4. Concurrency race (same room, same slot, 6 parallel bookings)
```
status codes: [201, 409, 409, 409, 409, 409]
successes=1 conflicts=5 (expected 1 success)
```

## 5. WAL replication
```
NOTICE:  relation "replication_probe" already exists, skipping
  OK: row 'replication_probe_tampere_1798022735' replicated to replica
=== turku ===
  primary -> replica state=streaming sync=async replica_in_recovery=t
NOTICE:  relation "replication_probe" already exists, skipping
  OK: row 'replication_probe_turku_1798022736' replicated to replica
```
