"""Central scheduling rules for lecture-room requests.

These are the checks a university timetabling office applies on top of the
plain approval workflow:

* official teaching timetable  - weekdays, 08:00-18:00
* capacity                     - a class must fit in the room
* priority                     - larger classes rank higher for the same slot
* conflicts                    - against confirmed reservations and other
                                 approved requests
"""
from __future__ import annotations

import datetime as dt
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import BookingRequest, Reservation

TEACHING_START = dt.time(8, 0)
TEACHING_END = dt.time(18, 0)


def validate_teaching_slot(day: dt.date, start: dt.time, end: dt.time) -> None:
    """Official timetable: classes run Monday-Friday inside teaching hours."""
    if end <= start:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "end_time must be after start_time"
        )
    if day.weekday() >= 5:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Official timetable: lecture requests are only accepted Monday to Friday",
        )
    if start < TEACHING_START or end > TEACHING_END:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Official timetable: lectures run between {TEACHING_START:%H:%M} and {TEACHING_END:%H:%M}",
        )


def priority_label(attendees: int, capacity: int) -> str:
    """Larger classes filling a room get priority over small ones.

    Used by the API output (see ``priority`` on booking requests) and by the
    approval ordering, which compares pending requests by attendees.
    """
    if capacity <= 0 or attendees <= 0:
        return "low"
    ratio = attendees / capacity
    if ratio >= 0.8:
        return "high"
    if ratio >= 0.5:
        return "medium"
    return "low"


def conflicting_request(
    db: Session,
    resource_id: int,
    day: dt.date,
    start: dt.time,
    end: dt.time,
    exclude_request: Optional[int] = None,
) -> Optional[BookingRequest]:
    """Another APPROVED request for the same room and overlapping time."""
    q = select(BookingRequest).where(
        BookingRequest.resource_id == resource_id,
        BookingRequest.requested_date == day,
        BookingRequest.status == "approved",
        BookingRequest.start_time < end,
        BookingRequest.end_time > start,
    )
    if exclude_request:
        q = q.where(BookingRequest.request_id != exclude_request)
    return db.execute(q).scalars().first()


def higher_priority_pending(
    db: Session, resource_id: int, day: dt.date, start: dt.time, end: dt.time,
    attendees: int, exclude_request: int,
) -> Optional[BookingRequest]:
    """A pending request for the same slot that seats more people than this one."""
    q = (
        select(BookingRequest)
        .where(
            BookingRequest.resource_id == resource_id,
            BookingRequest.requested_date == day,
            BookingRequest.status == "pending",
            BookingRequest.start_time < end,
            BookingRequest.end_time > start,
            BookingRequest.expected_attendees > attendees,
            BookingRequest.request_id != exclude_request,
        )
        .order_by(BookingRequest.expected_attendees.desc())
    )
    return db.execute(q).scalars().first()


def conflicting_reservation(
    db: Session, resource_id: int, day: dt.date, start: dt.time, end: dt.time
) -> Optional[Reservation]:
    q = select(Reservation).where(
        Reservation.resource_id == resource_id,
        Reservation.reservation_date == day,
        Reservation.status == "confirmed",
        Reservation.start_time < end,
        Reservation.end_time > start,
    )
    return db.execute(q).scalars().first()
