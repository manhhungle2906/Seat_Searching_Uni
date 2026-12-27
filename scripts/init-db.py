"""Automatic, idempotent database initialization for CampusReserve.

Runs once inside Docker Compose after all databases are healthy:
  1. waits for every primary (and replica) to accept connections
  2. creates the application role and applies every SQL migration, once per DB
  3. seeds deterministic demo data only on a freshly initialized installation
  4. waits for WAL replication to catch up

Safe to re-run: tracks applied migrations in a schema_migrations table and never
overwrites or truncates existing user data. Any failure exits non-zero with a
clear message so Compose surfaces it instead of starting a broken app.
"""
from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.config import CAMPUSES, get_settings  # noqa: E402

logging.basicConfig(level=logging.INFO, format="[init] %(levelname)s %(message)s")
log = logging.getLogger("init")

MIGRATIONS = ROOT / "database" / "migrations"


def engine_for(host: str, port: int, database: str, superuser: bool = False):
    s = get_settings()
    user = s.postgres_superuser if superuser else s.db_user
    password = s.postgres_superuser_password if superuser else s.db_password
    url = f"postgresql+psycopg://{user}:{password}@{host}:{port}/{database}"
    return create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})


def wait_for(host: str, port: int, database: str, label: str, superuser: bool = False, timeout: int = 120):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        try:
            eng = engine_for(host, port, database, superuser)
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
            eng.dispose()
            log.info("%s is accepting connections", label)
            return
        except SQLAlchemyError as exc:
            last = str(exc).splitlines()[0]
            time.sleep(1)
    raise RuntimeError(f"Timed out waiting for {label} ({host}:{port}/{database}): {last}")


def ensure_role(host: str, port: int, database: str):
    """Create the application role if absent; never change an existing password."""
    s = get_settings()
    eng = engine_for(host, port, database, superuser=True)
    with eng.begin() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_roles WHERE rolname = :u"), {"u": s.app_db_user}
        ).scalar()
        if not exists:
            escaped = s.app_db_password.replace("'", "''")
            conn.execute(
                text(f'CREATE ROLE "{s.app_db_user}" WITH LOGIN PASSWORD \'{escaped}\'')
            )
            log.info("Created application role %s on %s", s.app_db_user, host)
    eng.dispose()


def apply_migrations(host: str, port: int, database: str, label: str, files: list[Path]):
    s = get_settings()
    eng = engine_for(host, port, database, superuser=True)
    with eng.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "name VARCHAR(120) PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
            )
        )
        applied = set(conn.execute(text("SELECT name FROM schema_migrations")).scalars())
        for path in files:
            if path.name in applied:
                continue
            log.info("Applying %s to %s", path.name, label)
            sql = path.read_text()
            try:
                # Run statements one by one for clear error messages.
                for stmt in [p.strip() for p in sql.split(";") if p.strip() and not all(
                    line.strip().startswith("--") or not line.strip()
                    for line in p.strip().splitlines()
                )]:
                    conn.execute(text(stmt))
            except SQLAlchemyError as exc:
                raise RuntimeError(f"Migration {path.name} failed on {label}: {exc}") from exc
            conn.execute(text("INSERT INTO schema_migrations (name) VALUES (:n)"), {"n": path.name})
    eng.dispose()


def grant_app_privileges(host: str, port: int, database: str):
    s = get_settings()
    eng = engine_for(host, port, database, superuser=True)
    with eng.begin() as conn:
        conn.execute(text(f'GRANT ALL ON ALL TABLES IN SCHEMA public TO "{s.app_db_user}"'))
        conn.execute(text(f'GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO "{s.app_db_user}"'))
        conn.execute(
            text(
                f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO \"{s.app_db_user}\""
            )
        )
        conn.execute(
            text(
                f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO \"{s.app_db_user}\""
            )
        )
    eng.dispose()


def is_seeded() -> bool:
    """True when the shared auth database already has users."""
    s = get_settings()
    host = s.auth_db_host or "auth-db"
    eng = engine_for(host, 5432, s.auth_db_name)
    with eng.connect() as conn:
        count = conn.execute(text("SELECT count(*) FROM users")).scalar()
    eng.dispose()
    return count > 0


def report_counts():
    """Print row counts across all databases for diagnostics."""
    s = get_settings()
    eng = engine_for(s.auth_db_host or "auth-db", 5432, s.auth_db_name)
    with eng.connect() as conn:
        log.info("auth.users=%s", conn.execute(text("SELECT count(*) FROM users")).scalar())
    eng.dispose()
    for c in CAMPUSES:
        eng = engine_for(f"{c.key}-primary", 5432, c.database)
        with eng.connect() as conn:
            counts = {t: conn.execute(text(f"SELECT count(*) FROM {t}")).scalar()
                      for t in ["resources", "reservations", "maintenance", "booking_requests", "schema_migrations"]}
        eng.dispose()
        log.info("%s: %s", c.key, counts)


def main():
    s = get_settings()
    host = s.auth_db_host or "auth-db"
    port = 5432

    check_only = "--check-only" in sys.argv
    log.info("Waiting for all PostgreSQL instances to become ready...")
    wait_for(host, port, s.auth_db_name, "shared auth DB", superuser=True)
    ensure_role(host, port, s.auth_db_name)
    apply_migrations(host, port, s.auth_db_name, "shared auth DB", [MIGRATIONS / "0001_auth_schema.sql"])
    grant_app_privileges(host, port, s.auth_db_name)

    campus_migrations = sorted((MIGRATIONS / f).resolve() for f in (
        "0002_campus_schema.sql", "0003_demo_probes.sql", "0004_attendees.sql"
    ))
    for c in CAMPUSES:
        wait_for(f"{c.key}-primary", port, c.database, f"{c.key} primary", superuser=True)
        ensure_role(f"{c.key}-primary", port, c.database)
        apply_migrations(f"{c.key}-primary", port, c.database, f"{c.key} primary", campus_migrations)
        grant_app_privileges(f"{c.key}-primary", port, c.database)
        if c.replicated:
            wait_for(f"{c.key}-replica", port, c.database, f"{c.key} replica", superuser=True)

    if check_only:
        report_counts()
        log.info("Check complete")
        return

    if is_seeded():
        log.info("Existing data detected - skipping demo seed (preserving user data)")
    else:
        log.info("Fresh installation - seeding deterministic demo data...")
        from database.seeds.seed import seed_all

        seed_all()
        log.info("Demo data seeded successfully")

    # Ensure replicas have replayed the migrations (and seed, on first launch).
    for c in CAMPUSES:
        if not c.replicated:
            continue
        eng = engine_for(f"{c.key}-primary", port, c.database, superuser=True)
        deadline = time.monotonic() + 60
        while True:
            with eng.connect() as conn:
                state = conn.execute(
                    text("SELECT coalesce(max(state), 'none') FROM pg_stat_replication")
                ).scalar()
            if state == "streaming" or time.monotonic() >= deadline:
                break
            time.sleep(1)
        eng.dispose()
        if state != "streaming":
            raise RuntimeError(f"Replication for {c.key} is not streaming (state={state})")
        log.info("%s replica is streaming WAL", c.key)

    log.info("Initialization complete")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log.error("INITIALIZATION FAILED: %s", exc)
        sys.exit(1)
