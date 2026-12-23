"""Reservation business logic with concurrency control.

All availability checks and writes run on the campus PRIMARY, inside a
transaction, using ``SELECT ... FOR UPDATE`` on the resource row so concurrent
bookings for the same resource are serialized. Overlapping intervals are
rejected. Deadlocks are detected and reported.
"""
from __future__ import annotations

import datetime as dt
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import and_, func, select, text
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.orm import Session

from .config import Campus
from .models import Maintenance, Reservation, Resource


def _overlaps_query(resource_id: int, day: dt.date, start: dt.time, end: dt.time):
    return select(Reservation).where(
        Reservation.resource_id == resource_id,
        Reservation.reservation_date == day,
        Reservation.status == "confirmed",
        Reservation.start_time < end,
        Reservation.end_time > start,
    )


def lock_resource(db: Session, campus: Campus, resource_id: int) -> Resource:
    resource = (
        db.execute(
            select(Resource).where(Resource.resource_id == resource_id).with_for_update()
        )
        .scalars()
        .first()
    )
    if resource is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Resource {resource_id} not found in {campus.name}")
    return resource


def has_conflict(
    db: Session, resource_id: int, day: dt.date, start: dt.time, end: dt.time, exclude_reservation: Optional[int] = None
) -> Optional[Reservation]:
    q = _overlaps_query(resource_id, day, start, end)
    if exclude_reservation:
        q = q.where(Reservation.reservation_id != exclude_reservation)
    return db.execute(q).scalars().first()


def in_maintenance(db: Session, resource_id: int, day: dt.date) -> bool:
    return (
        db.execute(
            select(Maintenance).where(
                Maintenance.resource_id == resource_id,
                Maintenance.start_date <= day,
                Maintenance.end_date >= day,
                Maintenance.status != "cancelled",
            )
        )
        .scalars()
        .first()
        is not None
    )


def check_capacity(resource: Resource, attendees: int) -> None:
    """Business rule: a booking can never hold more people than the room seats."""
    if attendees > resource.capacity:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Room seats {resource.capacity} people but {attendees} attendees were requested",
        )


def create_reservation(
    db: Session,
    campus: Campus,
    user_id: int,
    resource_id: int,
    day: dt.date,
    start: dt.time,
    end: dt.time,
    purpose: str,
    expected_attendees: int = 0,
) -> Reservation:
    try:
        resource = lock_resource(db, campus, resource_id)
        if resource.status != "available":
            raise HTTPException(status.HTTP_409_CONFLICT, f"Resource is {resource.status}")
        check_capacity(resource, expected_attendees)
        if in_maintenance(db, resource_id, day):
            raise HTTPException(status.HTTP_409_CONFLICT, "Resource is under maintenance on that date")
        if has_conflict(db, resource_id, day, start, end):
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Another confirmed reservation overlaps this time slot"
            )
        reservation = Reservation(
            user_id=user_id,
            resource_id=resource_id,
            campus_id=campus.campus_id,
            reservation_date=day,
            start_time=start,
            end_time=end,
            status="confirmed",
            purpose=purpose,
            expected_attendees=expected_attendees,
        )
        db.add(reservation)
        db.flush()
        return reservation
    except OperationalError as exc:
        if "deadlock" in str(exc.orig).lower():
            raise HTTPException(status.HTTP_409_CONFLICT, "Deadlock detected, please retry")
        raise
    except DBAPIError as exc:
        if "deadlock" in str(exc.orig).lower():
            raise HTTPException(status.HTTP_409_CONFLICT, "Deadlock detected, please retry")
        raise
