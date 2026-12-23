from __future__ import annotations

import datetime as dt
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..config import CAMPUS_BY_ID, CAMPUS_BY_KEY, CAMPUSES, campus_from_ref
from ..database import campus_session
from ..models import Resource, ResourceType
from ..schemas import CampusOut, ResourceCreate, ResourceOut, ResourceSearchOut, ResourceUpdate
from ..services import has_conflict, in_maintenance

router = APIRouter(prefix="/api", tags=["resources"])


def to_out(resource: Resource) -> ResourceOut:
    campus = CAMPUS_BY_ID[resource.campus_id]
    return ResourceOut(
        resource_id=resource.resource_id,
        campus_id=resource.campus_id,
        resource_type_id=resource.resource_type_id,
        resource_name=resource.resource_name,
        description=resource.description,
        capacity=resource.capacity,
        location=resource.location,
        status=resource.status,
        campus_key=campus.key,
        campus_name=campus.name,
    )


@router.get("/campuses", response_model=List[CampusOut])
def list_campuses():
    return [
        CampusOut(
            campus_id=c.campus_id, key=c.key, campus_name=c.name, city=c.city,
            university_name=c.university, replicated=c.replicated,
        )
        for c in CAMPUSES
    ]


@router.get("/resource-types")
def list_resource_types(campus: str = "helsinki"):
    if campus not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus}'")
    with campus_session(CAMPUS_BY_KEY[campus], "replica") as db:
        rows = db.execute(select(ResourceType)).scalars().all()
        return [{"resource_type_id": r.resource_type_id, "name": r.name, "category": r.category} for r in rows]


@router.get("/resources/search", response_model=ResourceSearchOut)
def search_resources(
    campus: str = Query("all", description="Campus key or 'all'"),
    resource_type_id: Optional[int] = None,
    min_capacity: Optional[int] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    _user=Depends(get_current_user),
):
    keys = list(CAMPUS_BY_KEY) if campus == "all" else [campus]
    if campus != "all" and campus not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus}'")

    results: List[ResourceOut] = []
    failed: List[str] = []
    for key in keys:
        target = CAMPUS_BY_KEY[key]
        try:
            with campus_session(target, "replica") as db:
                q = select(Resource)
                if resource_type_id:
                    q = q.where(Resource.resource_type_id == resource_type_id)
                if min_capacity is not None:
                    q = q.where(Resource.capacity >= min_capacity)
                if status_filter:
                    q = q.where(Resource.status == status_filter)
                results.extend(to_out(r) for r in db.execute(q.order_by(Resource.resource_id)).scalars())
        except Exception:
            # Campus isolation: one unavailable campus does not break the rest,
            # but the caller must know the answer is incomplete.
            failed.append(key)
    return ResourceSearchOut(
        results=results,
        searched_campuses=len(keys),
        failed_campuses=failed,
        partial_failure=bool(failed),
    )


@router.get("/resources/{campus_key}/{resource_id}", response_model=ResourceOut)
def get_resource(campus_key: str, resource_id: int, _user=Depends(get_current_user)):
    if campus_key not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus_key}'")
    with campus_session(CAMPUS_BY_KEY[campus_key], "replica") as db:
        resource = db.get(Resource, resource_id)
        if resource is None:
            raise HTTPException(404, "Resource not found")
        return to_out(resource)


@router.get("/resources/{campus_key}/{resource_id}/availability")
def resource_availability(
    campus_key: str,
    resource_id: int,
    reservation_date: dt.date,
    start_time: dt.time,
    end_time: dt.time,
    _user=Depends(get_current_user),
):
    """Availability is always read from the campus PRIMARY to avoid stale data."""
    if campus_key not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus_key}'")
    if end_time <= start_time:
        raise HTTPException(400, "end_time must be after start_time")
    campus = CAMPUS_BY_KEY[campus_key]
    with campus_session(campus, "primary") as db:
        conflict = has_conflict(db, resource_id, reservation_date, start_time, end_time)
        maintenance = in_maintenance(db, resource_id, reservation_date)
        return {
            "available": conflict is None and not maintenance,
            "reason": "maintenance" if maintenance else ("conflict" if conflict else None),
            "conflicting_reservation": conflict.reservation_id if conflict else None,
            "checked_on": "primary",
        }


# ---------------------------------------------------------------- admin writes


@router.post("/admin/resources", response_model=ResourceOut, status_code=201)
def create_resource(
    campus_key: str,
    body: ResourceCreate,
    user=Depends(require_roles("admin")),
):
    if campus_key not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus_key}'")
    if user.role == "admin" and user.home_campus_id != CAMPUS_BY_KEY[campus_key].campus_id:
        # Admin may only manage their own campus in this prototype policy.
        raise HTTPException(403, "You may only manage resources on your home campus")
    with campus_session(CAMPUS_BY_KEY[campus_key], "primary") as db:
        if db.get(ResourceType, body.resource_type_id) is None:
            raise HTTPException(400, "Unknown resource_type_id")
        resource = Resource(campus_id=CAMPUS_BY_KEY[campus_key].campus_id, **body.model_dump())
        db.add(resource)
        db.flush()
        return to_out(resource)


@router.patch("/admin/resources/{campus_key}/{resource_id}", response_model=ResourceOut)
def update_resource(
    campus_key: str,
    resource_id: int,
    body: ResourceUpdate,
    user=Depends(require_roles("admin")),
):
    if campus_key not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus_key}'")
    if user.home_campus_id != CAMPUS_BY_KEY[campus_key].campus_id:
        raise HTTPException(403, "You may only manage resources on your home campus")
    with campus_session(CAMPUS_BY_KEY[campus_key], "primary") as db:
        resource = db.get(Resource, resource_id)
        if resource is None:
            raise HTTPException(404, "Resource not found")
        for field, value in body.model_dump(exclude_unset=True).items():
            setattr(resource, field, value)
        db.flush()
        return to_out(resource)


@router.delete("/admin/resources/{campus_key}/{resource_id}", status_code=204)
def deactivate_resource(campus_key: str, resource_id: int, user=Depends(require_roles("admin"))):
    if campus_key not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus_key}'")
    if user.home_campus_id != CAMPUS_BY_KEY[campus_key].campus_id:
        raise HTTPException(403, "You may only manage resources on your home campus")
    with campus_session(CAMPUS_BY_KEY[campus_key], "primary") as db:
        resource = db.get(Resource, resource_id)
        if resource is None:
            raise HTTPException(404, "Resource not found")
        resource.status = "inactive"
