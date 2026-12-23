# CampusReserve

Distributed university resource booking platform - React + FastAPI + PostgreSQL 16
(ten campus databases, three of which run an asynchronous streaming replica) on Docker Compose.

See `Agent.md` for the original specification, `docs/ARCHITECTURE.md` for the final
topology, `docs/DEMO_GUIDE.md` for the demo walkthrough and `docs/FAILOVER.md` for
the replication/failover trade-offs.

## Run everything

```bash
cp .env.example .env      # fill in local values on first setup
docker compose up --build -d
```

- Frontend: http://localhost:8080
- API / Swagger: http://localhost:8100/docs
- Database ports: 5540 (shared auth). Campus primaries: Helsinki 5541, Tampere 5543,
  Turku 5545, Aalto 5547, Jyväskylä 5549, Oulu 5551, Lappeenranta 5553, Vaasa 5555,
  Joensuu 5557, Rovaniemi 5559. Replicas (Helsinki/Tampere/Turku): 5542, 5544, 5546.
- Demo accounts: see `docs/DEMO_ACCOUNTS.md` (password `demo1234`).

## Roles at a glance

Public sign-up always creates a **student**. Higher roles are provisioned by a
campus admin through `POST /api/auth/staff` (same campus only, never another admin).

| Role | Can do |
| --- | --- |
| Student | Search all campuses, book ordinary rooms, cancel own reservations |
| Lecturer | Student actions + submit lecture-room requests |
| Scheduler | Review requests on every campus; only they (or an admin) can book lecture halls directly |
| Campus admin | Manage resources and maintenance on the home campus; create lecturer/scheduler staff there |

Stop without deleting data:

```bash
docker compose down
```

## Verify

```bash
./scripts/verify-replication.sh                    # WAL replication, all three replicated campuses
cd backend && .venv/bin/pytest -q                   # 32 automated API tests
API_BASE=http://127.0.0.1:8100 python3 scripts/api-e2e.py
API_BASE=http://127.0.0.1:8100 python3 scripts/api-concurrency.py
```

## Topology note (why 10 campuses, not 3)

The assignment (`Agent.md`) requires a minimum of three campuses and six separate
PostgreSQL instances. CampusReserve implements **ten** campuses with **thirteen**
campus instances (ten primaries + three streaming replicas) plus one shared auth
database. The three reference campuses keep the replicated topology the brief asks
for; the other seven are standalone primaries with identical schemas. Nothing from
the required design was removed - it was scaled out.

## Structure

```text
backend/     FastAPI app (campus routing, auth, RBAC, booking logic)
frontend/    React + Vite + Tailwind app
database/    init scripts, replication configs, SQL migrations, seed data
docs/        phase documentation and demo guide
scripts/     verification and migration scripts
docker-compose.yml
```
