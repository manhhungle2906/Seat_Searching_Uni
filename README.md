# CampusReserve - A distributed multi-campus room booking system

**Data-Intensive Systems - course project**

CampusReserve is a room-booking system for a network of **10 Finnish universities
and universities of applied sciences**. The focus of the project is not the UI but
the **distributed data layer**: every campus owns its rooms, reservations and
maintenance records in **its own PostgreSQL database**, physically separate from
the others.

---

## Contents

- [1. The problem](#1-the-problem)
- [2. Overall architecture](#2-overall-architecture)
- [3. Horizontal partitioning](#3-horizontal-partitioning)
- [4. Consistency and double-booking prevention](#4-consistency-and-double-booking-prevention)
- [5. Replication](#5-replication)
- [6. Authorisation (RBAC)](#6-authorisation-rbac)
- [7. The lecture-room request workflow](#7-the-lecture-room-request-workflow)
- [8. Sample data](#8-sample-data)
- [9. Quick start](#9-quick-start)
- [10. Testing](#10-testing)
- [11. Source layout](#11-source-layout)
- [12. Limitations and future work](#12-limitations-and-future-work)

---

## 1. The problem

A university network has many campuses, each with lecture halls, study rooms,
meeting rooms and equipment. The questions this project answers:

- How do you **search across all 10 campuses** without centralising the data?
- How do you **prevent double-booking** a room for the same slot, even when many
  students click at the same time?
- How does **one campus going down** not take down the whole system?
- How do you separate what a student, a lecturer, the scheduling office and an
  admin are allowed to do?

---

## 2. Overall architecture

The system runs **14 database containers**:

| Component               | Count | Purpose                                                            |
| ----------------------- | ----- | ------------------------------------------------------------------ |
| Campus primary database | 10    | One database `campus_<key>` per campus, holding that campus's data |
| Streaming replica       | 3     | WAL copy for Helsinki, Tampere, Turku (hot standby, read-only)     |
| Shared auth database    | 1     | `campusreserve_auth`: accounts, password hashes, roles (shared)    |

On top of that: a FastAPI backend, a React frontend, and nginx serving the frontend
and proxying `/api`.

The 10 campuses: Helsinki, Tampere, Turku, Aalto (Espoo), Jyväskylä, Oulu,
Lappeenranta (LUT), Vaasa, Joensuu (UEF), Rovaniemi (Lapland UAS).

> **Why 10 campuses but only 3 replicas?** The brief asks for a minimum of 3
> campuses and 6 separate instances (3 primaries + 3 replicas). I scaled out to 10
> institutions for richer data while keeping all 3 required primary/replica pairs
> (Helsinki, Tampere, Turku). The other 7 are standalone primaries so the stack
> stays light enough to run on a laptop. Nothing from the required design was
> removed.

### Diagram (the three replicated campuses)

```mermaid
flowchart TB
  NGINX[Nginx :8080<br/>React build + /api proxy] --> API[FastAPI :8000]
  API --> AUTH[(db-shared-auth)]
  API --> H1[(db-helsinki-primary)]
  API --> T1[(db-tampere-primary)]
  API --> K1[(db-turku-primary)]
  H1 -->|WAL streaming| H2[(db-helsinki-replica)]
  T1 -->|WAL streaming| T2[(db-tampere-replica)]
  K1 -->|WAL streaming| K2[(db-turku-replica)]
  API -.reads.-> H2
```

---

## 3. Horizontal partitioning

Resources, reservations, maintenance and booking requests are **partitioned by
campus**. A Tampere room exists only in Tampere's database; the other databases do
not contain that row at all.

This is not just tidiness - it is **fault isolation**: if one campus database dies,
the other nine keep working.

Search is a **scatter-gather** over the campus primaries. If a campus cannot be
reached, the API still returns the other campuses' data but **says so explicitly**:

```json
{
  "results": [ ... ],
  "searched_campuses": 10,
  "failed_campuses": ["vaasa"],
  "partial_failure": true
}
```

The frontend shows a matching warning so a user never mistakes a partial answer for
a complete one.

---

## 4. Consistency and double-booking prevention

Two students book the same room for the same hour. A plain check-then-insert could
let both succeed. The fix, inside **one transaction on the primary**:

1. `SELECT ... FROM resources WHERE resource_id = :id FOR UPDATE` - row lock, so two
   transactions for the same room are serialised.
2. Check the room is available and not under maintenance that day.
3. Check for an overlapping confirmed reservation
   (`start_time < requested_end AND end_time > requested_start`).
4. Insert, then commit.

Result: **exactly one** transaction wins; the rest get `409 Conflict`. PostgreSQL
deadlocks are translated to 409 too. `scripts/api-concurrency.py` shows it: 6
parallel requests -> 1 success, 5 conflicts.

Every booking decision reads from the **primary**, never a replica, so replication
lag can never affect correctness.

---

## 5. Replication

- `wal_level = replica`, `max_wal_senders = 10`, `wal_keep_size = 256MB`.
- Replicas are created with `pg_basebackup -R` and run as hot standbys
  (`pg_is_in_recovery() = true`).
- Replication is **asynchronous** - the realistic choice across a campus WAN. The
  Monitoring page reads `pg_stat_replication` (primary) and `pg_stat_wal_receiver`
  (replica) to show state, sync mode and replay lag.

**Trade-off (CAP):** the system is **CP** for writes on each campus - it would
rather refuse a write than accept two conflicting writers. Replicas are read-only
standbys; promotion is **manual**, because automatic promotion without a consensus
layer (quorum) risks **split-brain**. There is a detailed runbook in
`docs/FAILOVER.md`.

---

## 6. Authorisation (RBAC)

Central authentication (JWT), authorisation enforced per endpoint.

| Role                | Permissions                                                                            |
| ------------------- | -------------------------------------------------------------------------------------- |
| **Student**         | Search every campus, book ordinary rooms, cancel own bookings                          |
| **Lecturer**        | Student actions + submit lecture-room requests                                         |
| **Scheduling team** | Review requests on every campus; may book lecture halls directly                       |
| **Campus admin**    | Manage rooms and maintenance on the home campus; create lecturer/scheduler staff there |

Three security principles worth calling out:

1. **Public sign-up always creates a student.** You cannot register as admin or
   scheduler by sending a `role` field.
2. **Elevated roles are granted only by an admin**, through
   `POST /api/auth/staff`, and an admin can only create staff **on their own
   campus** and **cannot create another admin**.
3. **Lecture halls are centrally managed.** A student or lecturer booking a lecture
   hall through the ordinary reservation API is refused (403) and pointed to the
   request flow.

---

## 7. The lecture-room request workflow

A lecturer submits a request; the scheduling team approves it. On approval the
system applies the scheduling rules in `backend/app/scheduling.py`:

- **Official timetable**: Monday to Friday only, 08:00-18:00, end after start.
- **Capacity**: `expected_attendees <= room capacity` (enforced on booking and on approval).
- **Maintenance**: the room must not be under maintenance on that date.
- **Conflicts**: no overlap with confirmed reservations or other approved requests.
- **Priority**: a larger class is reviewed before a smaller one for the same slot.

This is a simple priority rule based on attendee count, **not** a full timetabling
algorithm based on real course enrolment or institution-specific policy - I state
that explicitly rather than overclaiming.

---

## 8. Sample data

`database/seeds/seed.py` generates the initial dataset once on first startup:

- **124 accounts**: 4 demo accounts (one per role) + 120 random students/lecturers.
- Per campus: **9 resources**, **110 reservations**, **12 maintenance records**,
  **15 booking requests**.

Totals: 90 resources, 1100 reservations, 120 maintenance records, 150 requests. The
data is deliberately consistent: reservations never overlap on the same room, and
lecture requests are created only by lecturers and only on weekdays.

Demo accounts (shared password `demo1234`):

| Role      | Email                    | Campus   |
| --------- | ------------------------ | -------- |
| Student   | `student@campus.ac.fi`   | Helsinki |
| Lecturer  | `lecturer@campus.ac.fi`  | Helsinki |
| Scheduler | `scheduler@campus.ac.fi` | Tampere  |
| Admin     | `admin@campus.ac.fi`     | Helsinki |

See `docs/DEMO_ACCOUNTS.md` for details.

---

## 9. Quick start

**Requirements:** Git, Docker Engine 24+, Docker Compose v2. No Python, Node, or
manual database setup is needed.

```bash
git clone https://github.com/manhhungle2906/Seat_Searching_Uni.git
cd Seat_Searching_Uni
cp .env.example .env
docker compose up --build -d
```

On the first launch, an `init` service waits for all 14 PostgreSQL instances,
creates the application role, applies every migration, and loads the demo data
automatically. The backend only starts after `init` succeeds. You can open the
app as soon as the containers are up - no manual migration or seed command is
required.

- Frontend: http://localhost:8080
- API / Swagger: http://localhost:8100/docs
- Database ports: 5540 (shared auth). Campus primaries: Helsinki 5541, Tampere
  5543, Turku 5545, Aalto 5547, Jyväskylä 5549, Oulu 5551, Lappeenranta 5553,
  Vaasa 5555, Joensuu 5557, Rovaniemi 5559. Replicas (Helsinki/Tampere/Turku):
  5542, 5544, 5546.

Stop without losing data: `docker compose down`

### Automatic initialization

`init/Dockerfile` + `scripts/init-db.py` run once per fresh deployment:

1. Wait until every primary and replica accepts connections.
2. Create the `campusreserve` application role if missing.
3. Apply SQL migrations in `database/migrations/`, recording each in a
   `schema_migrations` table so they are never applied twice.
4. Grant privileges to the application role on all tables and sequences.
5. Seed demo data **only if the auth database has no users** - so restarts and
   rebuilds never duplicate records or overwrite data you created.
6. Wait for WAL replication to reach `streaming` on all three replicated pairs.

Any failure prints an explicit `[init] ERROR` and stops the backend from
starting. Sensible local defaults live in `.env.example`; a `.env` file is
optional (create one only to override credentials or secrets).

### Optional manual commands (troubleshooting only)

```bash
# Re-run initialization (safe; skips seeding if data already exists)
docker compose run --rm init

# Force-reset demo data (DELETES all users, reservations and requests)
docker compose exec init python -c "from database.seeds.seed import seed_all; seed_all(force=True)"

# Reset the entire deployment to a brand-new state (DELETES all Docker volumes)
docker compose down -v && docker compose up --build
```

> **Warning:** `docker compose down -v` and `seed_all(force=True)` permanently
> delete all data in the PostgreSQL volumes. Only use them when you want to
> discard everything and start over.

### Troubleshooting

| Symptom                             | What to check                                                                                              |
| ----------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `init` keeps waiting for a database | `docker compose ps`; `docker compose logs <db-service>`; make sure no other process uses ports 5540-5559   |
| `init` fails on a migration         | `docker compose logs init` shows the exact migration and error; do not start the backend until it is fixed |
| Empty dashboard or missing accounts | `docker compose logs init`; confirm `SELECT count(*) FROM users` on `db-shared-auth` is 124                |
| Backend cannot connect to a campus  | `docker compose logs backend`; verify `DB_PORT_OVERRIDE=5432` is set in Compose                            |
| Port 8080 or 8100 already in use    | Stop the conflicting service or change the host ports in `docker-compose.yml`                              |
| Need fresh demo data                | Run `docker compose down -v && docker compose up --build` (destroys all data)                              |

---

## 10. Testing

| Command                              | What it proves                                                                                                                                          |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `cd backend && .venv/bin/pytest -q`  | 32 API tests: auth, RBAC, privilege-escalation guard, partitioning, search, booking, conflicts, capacity, timetable, priority, maintenance, replication |
| `python3 scripts/api-e2e.py`         | 27 end-to-end checks against the running stack                                                                                                          |
| `python3 scripts/api-concurrency.py` | 6 parallel bookings -> exactly 1 success                                                                                                                |
| `./scripts/verify-replication.sh`    | WAL streaming and an inserted row reaching the replica                                                                                                  |

Latest run on this version: **pytest 32 passed**, e2e **ALL PASSED**, concurrency
**1 success / 5 conflicts**, replication **streaming/async** on all 3 pairs.

---

## 11. Source layout

```text
backend/     FastAPI (campus routing, auth, RBAC, booking logic, scheduling)
frontend/    React + Vite + Tailwind
database/    SQL migrations, replication config, seed
docs/        per-phase documentation, architecture, demo, failover
scripts/     migrations, replication check, e2e, concurrency
docker-compose.yml
```

---

## 12. Limitations and future work

- **No automatic failover**: replicas are read-only standbys and promotion is
  manual. Doing it properly needs a quorum mechanism such as Patroni/etcd.
- Replication is asynchronous, so a replica can lag by milliseconds; all booking
  decisions run on the primary, so correctness is unaffected.
- Cross-campus search has no global transaction - reasonable, since each
  reservation belongs to exactly one campus.
- The admin UI only manages the admin's own campus by design (RBAC).

