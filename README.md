# CampusReserve

Distributed university resource booking platform - React + FastAPI + PostgreSQL 16
(three campus primaries, each with an asynchronous streaming replica) on Docker Compose.

See `Agent.md` for the full specification, `docs/DEMO_GUIDE.md` for the demo walkthrough
and `DEVELOPMENT_STATUS.md` for what has been verified.

## Run everything

```bash
cp .env.example .env      # fill in local values on first setup
docker compose up --build -d
```

- Frontend: http://localhost:8080
- API / Swagger: http://localhost:8100/docs
- Database ports: 5540 (auth), 5541-5546 (campus primaries and replicas)

Stop without deleting data:

```bash
docker compose down
```

## Verify

```bash
./scripts/verify-replication.sh                    # WAL replication, all three campuses
API_BASE=http://127.0.0.1:8100 python3 scripts/api-e2e.py
API_BASE=http://127.0.0.1:8100 python3 scripts/api-concurrency.py
```

## Structure

```text
backend/     FastAPI app (campus routing, auth, RBAC, booking logic)
frontend/    React + Vite + Tailwind app
database/    init scripts, replication configs, SQL migrations, seed data
docs/        phase documentation and demo guide
scripts/     verification and migration scripts
docker-compose.yml
DEVELOPMENT_STATUS.md
```
