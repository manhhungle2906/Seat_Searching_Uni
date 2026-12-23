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
- `database/seeds/seed.py` regenerates 124 users (4 demo role accounts + students/lecturers) and per campus: 9 resources, 110 reservations, 12 maintenance records, 15 booking requests (only lecturers own requests).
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
| Automated pytest suite (`backend/tests`) | Pass (32 tests) |

## Documentation
- `docs/ARCHITECTURE.md` - topology (10 campuses), routing, concurrency, replication trade-offs, RBAC.
- `docs/REQUIREMENTS_TRACEABILITY.md` - every requirement mapped to code and evidence.
- `docs/DEMO_GUIDE.md` - how to demonstrate the system.
- `Makefile` - common commands.

## Scale-out: ten campuses
- 10 Finnish higher-education institutions each own a separate PostgreSQL database (`campus_<key>`).
- Helsinki, Tampere and Turku also run an asynchronous streaming replica (3 replicas); the other 7 are standalone primaries to keep the stack light.
- Backend pytest (32 tests) and the frontend (all campus lists come from `GET /api/campuses`) were re-verified after the expansion.

## Hardening round (review fixes)
- **Privilege escalation fixed**: public `POST /api/auth/register` always creates a `student`; privileged roles are granted only through admin-only `POST /api/auth/staff`.
- **Demo proofs**: the probe endpoints that write data are now `POST` and limited to scheduler/admin.
- **Capacity**: `expected_attendees` is stored on reservations and requests, and `expected_attendees <= capacity` is enforced on booking and on approval.
- **Scheduling rules**: requests are limited to the official timetable (Mon-Fri, 08:00-18:00), checked for maintenance, room and approved-request conflicts, and larger classes get priority.
- **Seed data**: lecture requests belong only to lecturers; reservations never overlap.
- Data volumes now: 124 users, 90 resources, 1,100 reservations, 120 maintenance records, 150 booking requests (9 resources / 110 reservations / 12 maintenance / 15 requests per campus).
- **Failover**: documented as a deliberate trade-off in `docs/FAILOVER.md` (no automatic promotion to avoid split-brain; manual runbook included).

## Second review round
- **Staff provisioning scoped**: `POST /api/auth/staff` is admin-only, limited to the admin's home campus, and refuses to create another admin (`test_admin_cannot_create_staff_on_other_campus`, `test_admin_cannot_create_another_admin`).
- **Lecture halls are centrally managed**: a student/lecturer booking a Lecture Room through `POST /api/reservations` gets 403 and is pointed at the lecture-request flow (`test_student_cannot_book_lecture_room_directly`).
- **Time validation shared**: booking requests now reject `end_time <= start_time` like reservations, at schema level and in `validate_teaching_slot`.
- **Priority surfaced**: booking-request output includes `priority` (high/medium/low) from `priority_label`, so the scheduler UI shows it.
- **Search reports partial failures**: `/api/resources/search` returns `{results, searched_campuses, failed_campuses, partial_failure}` instead of silently skipping an unreachable campus.
- **Maintenance clash**: scheduling maintenance over a confirmed reservation returns 409 (`test_maintenance_cannot_overlap_confirmed_reservation`).
- Automated tests: **32 passed** (`backend/tests/test_api.py`); e2e and concurrency scripts still pass.

## Remaining / limitations
- No automatic failover (documented limitation): replicas are read-only standbys; promoting one is a manual step.
- Asynchronous replication can lag by milliseconds; every booking decision is read from the primary, so this never affects correctness.
- The admin UI manages only the admin's home campus by design (RBAC).
