"""Database engine management and campus-based routing.

Every campus owns an independent PostgreSQL primary (writes) and an
asynchronous streaming replica (read-only queries). Engines are created lazily
and cached per (campus, role).
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Dict, Generator, Iterator, List, Optional, Tuple

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from .config import CAMPUSES, Campus, get_settings

log = logging.getLogger("campusreserve.db")

_engines: Dict[Tuple[str, str], Engine] = {}
_sessions: Dict[Tuple[str, str], sessionmaker] = {}


def _port(campus: Campus, role: str, override: Optional[int]) -> int:
    if override:
        return override
    return campus.primary_port if role == "primary" else campus.replica_port


def _host(campus: Campus, role: str, host: str) -> str:
    if host == "localhost":
        return "localhost"
    return campus.primary_host if role == "primary" else campus.replica_host


def get_engine(campus: Campus, role: str = "primary") -> Engine:
    settings = get_settings()
    if role == "replica" and not campus.replicated:
        role = "primary"  # standalone campus: reads fall back to the primary
    key = (campus.key, role)
    if key not in _engines:
        host = _host(campus, role, settings.db_host)
        port = _port(campus, role, settings.db_port_override)
        url = (
            f"postgresql+psycopg://{settings.db_user}:{settings.db_password}"
            f"@{host}:{port}/{campus.database}"
        )
        _engines[key] = create_engine(
            url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            connect_args={"connect_timeout": settings.db_connect_timeout},
        )
        _sessions[key] = sessionmaker(bind=_engines[key], expire_on_commit=False)
    return _engines[key]


def get_auth_engine() -> Engine:
    settings = get_settings()
    key = ("auth", "primary")
    if key not in _engines:
        host = settings.auth_db_host or settings.db_host
        port = settings.db_port_override or 5540
        url = (
            f"postgresql+psycopg://{settings.db_user}:{settings.db_password}"
            f"@{host}:{port}/{settings.auth_db_name}"
        )
        _engines[key] = create_engine(
            url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            connect_args={"connect_timeout": settings.db_connect_timeout},
        )
        _sessions[key] = sessionmaker(bind=_engines[key], expire_on_commit=False)
    return _engines[key]


@contextmanager
def campus_session(campus: Campus, role: str = "primary") -> Generator[Session, None, None]:
    """Yield a session bound to one campus database. Rolls back on error."""
    if role == "replica" and not campus.replicated:
        role = "primary"
    factory = _sessions.get((campus.key, role))
    if factory is None:
        get_engine(campus, role)
        factory = _sessions[(campus.key, role)]
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def auth_session() -> Generator[Session, None, None]:
    get_auth_engine()
    factory = _sessions[("auth", "primary")]
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_connection(campus: Campus, role: str = "primary") -> dict:
    """Health probe for one campus database."""
    engine = get_engine(campus, role)
    info = {"campus": campus.name, "role": role, "status": "unknown", "in_recovery": None, "lag_seconds": None}
    try:
        with engine.connect() as conn:
            info["in_recovery"] = conn.execute(text("select pg_is_in_recovery()")).scalar()
            conn.execute(text("select 1"))
            info["status"] = "up"
            if role == "replica":
                row = conn.execute(
                    text(
                        "select extract(epoch from replay_lag) from pg_stat_replication limit 1"
                    )
                ).first()
                if row and row[0] is not None:
                    info["lag_seconds"] = float(row[0])
    except Exception as exc:  # connection failed
        info["status"] = "down"
        info["error"] = str(exc).splitlines()[0][:200]
    return info


def available_campuses() -> List[Campus]:
    """Campuses whose primary is reachable right now (campus isolation)."""
    return [c for c in CAMPUSES if check_connection(c)["status"] == "up"]


def replica_lag(campus: Campus) -> Optional[float]:
    """Replication lag in seconds taken from the primary's WAL sender stats."""
    try:
        engine = get_engine(campus, "primary")
        with engine.connect() as conn:
            row = conn.execute(
                text("select extract(epoch from replay_lag) from pg_stat_replication limit 1")
            ).first()
            return float(row[0]) if row and row[0] is not None else None
    except Exception:
        return None
