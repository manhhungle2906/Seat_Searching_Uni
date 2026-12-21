# CampusReserve - Development Status

Everything below was executed against the real stack, not assumed.

## Phase 1 - Infrastructure: DONE
- Docker Compose with 3 campus primaries + 3 asynchronous streaming replicas + shared auth DB.
- WAL replication verified: `streaming` / `async`, replica in recovery.
- Row inserted on each primary became visible on its replica (`scripts/verify-replication.sh`).
- Replica rejects writes; campus data isolated; distinct `system_identifier` per primary.

## Phase 2 - Backend: DONE
- FastAPI app in `backend/app` with campus routing (`database.py`): writes/availability checks on primaries, read-only listings on replicas.
- Models, SQL schema migrations (`database/migrations`), JWT auth, bcrypt hashing, RBAC.
- Endpoints: auth (login/register/me), campuses, resource types, resource search/detail, admin resource CRUD, reservations (create/list/cancel), booking requests (create/list/approve/reject), maintenance, system health/databases/replication-status.
- Concurrency control: `SELECT ... FOR UPDATE` on the resource row + overlap check inside a transaction; deadlock errors reported as 409.
- Verified: `scripts/api-e2e.py` (all checks pass) and `scripts/api-concurrency.py` (1 of 6 parallel bookings succeeds).

## Phase 3 - Data: DONE
- `database/seeds/seed.py` regenerates 50 users (4 demo role accounts) and per campus: 9 resources, 110 reservations, 12 maintenance records, 15 booking requests.
- Verified horizontal partitioning and that schema/data replicate to all replicas.

## Phase 4 - Frontend: DONE
- React + TypeScript + Vite (Vite 8) + Tailwind 4, TanStack Query, React Router, React Hook Form + Zod, Lucide, Recharts.
- Pages: Login, Dashboard (Recharts bar chart of resources per campus), Search & book (live availability indicator read from the primary), Reservations, Lecture requests (lecturer), Scheduling, Admin resources (create / edit / deactivate / schedule maintenance), Database health, Database lab (one-click partitioning and replication proofs), 404 page.
- Global error boundary wraps the router.
- Verified in a real browser: login as scheduler and admin, cross-campus search, booking, edit form, Database lab (partitioning proof: row in exactly 1 DB; replication proof: replicated in ~4.7 ms), 404 route.

## Phase 5 - Integration: DONE
- Frontend talks to the real API only (no mock data).
- `docker compose up -d --build backend frontend` runs the backend on :8100 and frontend on :8080 (nginx proxies `/api`).
- `frontend` waits for a healthy backend.

## Phase 6 - Verification: DONE
| Check | Result |
|---|---|
| Docker startup of whole stack | Pass |
| Six separate PostgreSQL instances | Pass |
| Asynchronous streaming replication | Pass |
| Horizontal partitioning | Pass |
| Cross-campus search | Pass |
| Reservation conflict prevention (parallel) | Pass (1 of 6) |
| RBAC enforcement | Pass |
| Campus isolation (Turku stopped) | Pass |
| Frontend served in Docker | Pass (HTTP 200 on all routes) |
| Automated pytest suite (`backend/tests`) | Pass (18 tests) |

## Documentation
- `docs/ARCHITECTURE.md` - topology (10 campuses), routing, concurrency, replication trade-offs, RBAC.
- `docs/REQUIREMENTS_TRACEABILITY.md` - every requirement mapped to code and evidence.
- `docs/DEMO_GUIDE.md` - how to demonstrate the system.
- `Makefile` - common commands.

## Scale-out: ten campuses
- 10 Finnish higher-education institutions each own a separate PostgreSQL database (`campus_<key>`).
- Helsinki, Tampere and Turku also run an asynchronous streaming replica (3 replicas); the other 7 are standalone primaries to keep the stack light.
- Backend pytest (18 tests) and the frontend (all campus lists come from `GET /api/campuses`) were re-verified after the expansion.

## Remaining / limitations
- No automatic failover (documented limitation): replicas are read-only standbys; promoting one is a manual step.
- Asynchronous replication can lag by milliseconds; every booking decision is read from the primary, so this never affects correctness.
- The admin UI manages only the admin's home campus by design (RBAC).
