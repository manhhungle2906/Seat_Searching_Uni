"""Demonstration endpoints that prove the distributed architecture with real SQL.

The two proof endpoints WRITE a probe row, so they are POST and restricted to
scheduler/admin - a GET must stay safe and read-only.
"""
from __future__ import annotations

import time
import uuid
from typing import Dict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text

from ..auth import get_current_user, require_roles
from ..config import CAMPUS_BY_KEY, CAMPUSES
from ..database import campus_session

router = APIRouter(prefix="/api/system", tags=["system-demo"])

_PRIVILEGED = require_roles("scheduler", "admin")


def _probe_id(campus_key: str) -> str:
    return f"{campus_key}-{uuid.uuid4().hex[:8]}"


def _exists(campus_key: str, probe_id: str, role: str = "primary") -> bool:
    campus = CAMPUS_BY_KEY[campus_key]
    with campus_session(campus, role) as db:
        row = db.execute(
            text("select count(*) from demo_probes where probe_id = :p"), {"p": probe_id}
        ).scalar()
        return bool(row)


@router.post("/partitioning-proof")
def partitioning_proof(campus_key: str = "helsinki", _user=Depends(_PRIVILEGED)):
    if campus_key not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus_key}'")
    probe = _probe_id(campus_key)
    target = CAMPUS_BY_KEY[campus_key]
    with campus_session(target, "primary") as db:
        db.execute(
            text("insert into demo_probes (probe_id, campus_id) values (:p, :c)"),
            {"p": probe, "c": target.campus_id},
        )
    # Give replicas a moment, then count where the row actually lives.
    time.sleep(0.5)
    found: Dict[str, int] = {}
    for c in CAMPUSES:
        try:
            with campus_session(c, "primary") as db:
                found[c.key] = db.execute(
                    text("select count(*) from demo_probes where probe_id = :p"), {"p": probe}
                ).scalar()
        except Exception:
            found[c.key] = -1
    total = sum(v for v in found.values() if v > 0)
    return {
        "probe_id": probe,
        "written_to": campus_key,
        "found_in": found,
        "databases_containing_row": total,
        "horizontally_partitioned": total == 1 and found.get(campus_key, 0) == 1,
    }


@router.post("/replication-proof")
def replication_proof(campus_key: str = "helsinki", _user=Depends(_PRIVILEGED)):
    if campus_key not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus_key}'")
    campus = CAMPUS_BY_KEY[campus_key]
    probe = _probe_id(campus_key)
    started = time.perf_counter()
    with campus_session(campus, "primary") as db:
        db.execute(
            text("insert into demo_probes (probe_id, campus_id) values (:p, :c)"),
            {"p": probe, "c": campus.campus_id},
        )
    primary_visible = _exists(campus_key, probe, "primary")
    replica_visible = False
    lag_ms = None
    for _ in range(40):  # up to ~4 seconds
        try:
            if _exists(campus_key, probe, "replica"):
                replica_visible = True
                lag_ms = round((time.perf_counter() - started) * 1000, 1)
                break
        except Exception:
            pass
        time.sleep(0.1)
    return {
        "probe_id": probe,
        "campus": campus.name,
        "visible_on_primary": primary_visible,
        "visible_on_replica": replica_visible,
        "replication_delay_ms": lag_ms,
        "replicated": primary_visible and replica_visible,
    }


@router.get("/counts")
def database_counts(_user=Depends(get_current_user)):
    """Row counts per campus database - makes horizontal partitioning visible."""
    out = []
    for campus in CAMPUSES:
        entry = {"campus": campus.key, "campus_name": campus.name, "reachable": True}
        try:
            with campus_session(campus, "replica") as db:
                for table in ("resources", "reservations", "maintenance", "booking_requests"):
                    entry[table] = db.execute(text(f"select count(*) from {table}")).scalar()
        except Exception:
            entry["reachable"] = False
        out.append(entry)
    return out
