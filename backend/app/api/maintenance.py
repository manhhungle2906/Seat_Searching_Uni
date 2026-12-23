from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from ..auth import get_current_user, require_roles
from ..config import CAMPUS_BY_ID, CAMPUS_BY_KEY
from ..database import campus_session
from ..models import Maintenance, Reservation
from ..schemas import MaintenanceCreate, MaintenanceListOut, MaintenanceOut

router = APIRouter(prefix="/api", tags=["maintenance"])


def maint_out(m: Maintenance) -> MaintenanceOut:
    return MaintenanceOut(
        maintenance_id=m.maintenance_id,
        resource_id=m.resource_id,
        campus_id=m.campus_id,
        start_date=m.start_date,
        end_date=m.end_date,
        description=m.description,
        status=m.status,
        campus_key=CAMPUS_BY_ID[m.campus_id].key,
    )


@router.post("/maintenance", response_model=MaintenanceOut, status_code=201)
def schedule_maintenance(body: MaintenanceCreate, user=Depends(require_roles("admin"))):
    from ..config import campus_from_ref

    try:
        campus, resource_id = campus_from_ref(body.resource_ref)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    if user.home_campus_id != campus.campus_id:
        raise HTTPException(403, "You may only manage your home campus")
    if body.end_date < body.start_date:
        raise HTTPException(400, "end_date must be on or after start_date")
    with campus_session(campus, "primary") as db:
        clash = db.execute(
            select(Reservation).where(
                Reservation.resource_id == resource_id,
                Reservation.status == "confirmed",
                Reservation.reservation_date >= body.start_date,
                Reservation.reservation_date <= body.end_date,
            )
        ).scalars().first()
        if clash is not None:
            raise HTTPException(
                409,
                f"Resource has a confirmed reservation (#{clash.reservation_id}) on "
                f"{clash.reservation_date} - cancel it or schedule maintenance for another date",
            )
        record = Maintenance(
            resource_id=resource_id,
            campus_id=campus.campus_id,
            start_date=body.start_date,
            end_date=body.end_date,
            description=body.description,
            status=body.status,
        )
        db.add(record)
        db.flush()
        return maint_out(record)


@router.get("/maintenance", response_model=MaintenanceListOut)
def list_maintenance(campus: str = "all", _user=Depends(get_current_user)):
    keys = list(CAMPUS_BY_KEY) if campus == "all" else [campus]
    if campus != "all" and campus not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus}'")
    out: List[MaintenanceOut] = []
    failed: List[str] = []
    for key in keys:
        try:
            with campus_session(CAMPUS_BY_KEY[key], "replica") as db:
                out.extend(maint_out(m) for m in db.execute(select(Maintenance).order_by(Maintenance.maintenance_id.desc())).scalars())
        except Exception:
            failed.append(key)
    return MaintenanceListOut(
        results=out, searched_campuses=len(keys), failed_campuses=failed, partial_failure=bool(failed)
    )
