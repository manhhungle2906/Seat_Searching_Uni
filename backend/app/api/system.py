from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import text

from ..config import CAMPUSES, get_settings
from ..database import campus_session, check_connection, get_auth_engine, replica_lag
from ..auth import get_current_user

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/health")
def health():
    auth_ok = True
    try:
        with get_auth_engine().connect() as conn:
            conn.execute(text("select 1"))
    except Exception:
        auth_ok = False
    return {
        "api": "up",
        "auth_db": "up" if auth_ok else "down",
        "campuses": [check_connection(c) for c in CAMPUSES],
    }


@router.get("/databases")
def databases(_user=Depends(get_current_user)):
    rows = []
    for c in CAMPUSES:
        primary = check_connection(c, "primary")
        replica = check_connection(c, "replica") if c.replicated else None
        rows.append(
            {
                "campus_id": c.campus_id,
                "key": c.key,
                "campus": c.name,
                "city": c.city,
                "university": c.university,
                "database": c.database,
                "replicated": c.replicated,
                "primary": primary,
                "replica": replica,
            }
        )
    return rows


@router.get("/replication-status")
def replication_status(_user=Depends(get_current_user)):
    out: List[dict] = []
    for c in CAMPUSES:
        entry = {"campus": c.name, "key": c.key, "replicated": c.replicated,
                 "primary": "down", "replica": "down", "state": None,
                 "sync_state": None, "replay_lag_seconds": None}
        try:
            with campus_session(c, "primary") as db:
                row = db.execute(
                    text(
                        "select state, sync_state, extract(epoch from replay_lag) "
                        "from pg_stat_replication limit 1"
                    )
                ).first()
                if row:
                    entry.update(state=row[0], sync_state=row[1], replay_lag_seconds=float(row[2]) if row[2] is not None else None)
                entry["primary"] = "up"
            if c.replicated:
                with campus_session(c, "replica") as db:
                    rec = db.execute(text("select pg_is_in_recovery()")).scalar()
                    entry["replica"] = "up (in recovery)" if rec else "up (not in recovery!)"
            else:
                entry["replica"] = "n/a (standalone)"
                entry["state"] = entry["state"] or "standalone"
        except Exception as exc:
            entry["error"] = str(exc).splitlines()[0][:160]
        out.append(entry)
    return out
