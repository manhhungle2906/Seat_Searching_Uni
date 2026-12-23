from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from ..auth import get_current_user, require_roles
from ..config import CAMPUS_BY_ID, CAMPUS_BY_KEY, CAMPUSES, campus_from_ref
from ..database import campus_session
from ..models import BookingRequest, Reservation, Resource, ResourceType
from ..schemas import (
    BookingRequestCreate,
    BookingRequestListOut,
    BookingRequestOut,
    ReservationCreate,
    ReservationListOut,
    ReservationOut,
)
from ..services import create_reservation, has_conflict, in_maintenance, lock_resource
from ..scheduling import (
    conflicting_request,
    conflicting_reservation,
    higher_priority_pending,
    priority_label,
    validate_teaching_slot,
)

router = APIRouter(prefix="/api", tags=["bookings"])


def reservation_out(r: Reservation) -> ReservationOut:
    return ReservationOut(
        reservation_id=r.reservation_id,
        user_id=r.user_id,
        resource_id=r.resource_id,
        campus_id=r.campus_id,
        reservation_date=r.reservation_date,
        start_time=r.start_time,
        end_time=r.end_time,
        status=r.status,
        purpose=r.purpose,
        expected_attendees=r.expected_attendees,
        campus_key=CAMPUS_BY_ID[r.campus_id].key,
    )


def request_out(r: BookingRequest, capacity: int = 0) -> BookingRequestOut:
    return BookingRequestOut(
        request_id=r.request_id,
        user_id=r.user_id,
        resource_id=r.resource_id,
        campus_id=r.campus_id,
        requested_date=r.requested_date,
        start_time=r.start_time,
        end_time=r.end_time,
        purpose=r.purpose,
        status=r.status,
        expected_attendees=r.expected_attendees,
        priority=priority_label(r.expected_attendees, capacity),
        reviewed_by=r.reviewed_by,
        campus_key=CAMPUS_BY_ID[r.campus_id].key,
    )


# ------------------------------------------------------------------ reservations


@router.post("/reservations", response_model=ReservationOut, status_code=201)
def create_reservation_endpoint(body: ReservationCreate, user=Depends(get_current_user)):
    try:
        campus, resource_id = campus_from_ref(body.resource_ref)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    # Availability checks and writes always run on the PRIMARY.
    with campus_session(campus, "primary") as db:
        resource = lock_resource(db, campus, resource_id)
        rtype = db.get(ResourceType, resource.resource_type_id)
        if rtype is not None and rtype.name == "Lecture Room" and user.role not in ("scheduler", "admin"):
            # Lecture halls are centrally managed: go through a booking request.
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Lecture rooms are allocated by the scheduling team. Submit a lecture request instead.",
            )
        reservation = create_reservation(
            db, campus, user.user_id, resource_id, body.reservation_date,
            body.start_time, body.end_time, body.purpose, body.expected_attendees,
        )
        return reservation_out(reservation)


@router.get("/reservations", response_model=ReservationListOut)
def list_reservations(
    campus: str = "all",
    all_users: bool = False,
    user=Depends(get_current_user),
):
    keys = list(CAMPUS_BY_KEY) if campus == "all" else [campus]
    if campus != "all" and campus not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus}'")
    out: List[ReservationOut] = []
    failed: List[str] = []
    for key in keys:
        try:
            # Read-only listing can use the replica.
            with campus_session(CAMPUS_BY_KEY[key], "replica") as db:
                q = select(Reservation).order_by(Reservation.reservation_id.desc())
                if not (all_users and user.role in ("admin", "scheduler")):
                    q = q.where(Reservation.user_id == user.user_id)
                out.extend(reservation_out(r) for r in db.execute(q).scalars())
        except Exception:
            # Campus isolation: keep the rest, but never hide the gap.
            failed.append(key)
    return ReservationListOut(
        results=out, searched_campuses=len(keys), failed_campuses=failed, partial_failure=bool(failed)
    )


@router.post("/reservations/{campus_key}/{reservation_id}/cancel", response_model=ReservationOut)
def cancel_reservation(campus_key: str, reservation_id: int, user=Depends(get_current_user)):
    if campus_key not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus_key}'")
    with campus_session(CAMPUS_BY_KEY[campus_key], "primary") as db:
        reservation = db.get(Reservation, reservation_id)
        if reservation is None:
            raise HTTPException(404, "Reservation not found")
        if reservation.user_id != user.user_id and user.role not in ("admin", "scheduler"):
            raise HTTPException(403, "You can only cancel your own reservations")
        if reservation.status == "cancelled":
            raise HTTPException(409, "Reservation already cancelled")
        reservation.status = "cancelled"
        db.flush()
        return reservation_out(reservation)


# -------------------------------------------------------------- booking requests


@router.post("/booking-requests", response_model=BookingRequestOut, status_code=201)
def create_booking_request(
    body: BookingRequestCreate, user=Depends(require_roles("lecturer", "scheduler", "admin"))
):
    try:
        campus, resource_id = campus_from_ref(body.resource_ref)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    with campus_session(campus, "primary") as db:
        resource = lock_resource(db, campus, resource_id)
        if resource.status != "available":
            raise HTTPException(409, f"Resource is {resource.status}")
        validate_teaching_slot(body.requested_date, body.start_time, body.end_time)
        if body.expected_attendees > resource.capacity:
            raise HTTPException(
                409,
                f"Lecture Hall seats {resource.capacity} but {body.expected_attendees} students were requested",
            )
        if in_maintenance(db, resource_id, body.requested_date):
            raise HTTPException(409, "Resource is under maintenance on that date")
        if has_conflict(db, resource_id, body.requested_date, body.start_time, body.end_time):
            raise HTTPException(409, "A confirmed reservation already occupies this slot")
        request = BookingRequest(
            user_id=user.user_id,
            resource_id=resource_id,
            campus_id=campus.campus_id,
            requested_date=body.requested_date,
            start_time=body.start_time,
            end_time=body.end_time,
            purpose=body.purpose,
            expected_attendees=body.expected_attendees,
            status="pending",
        )
        db.add(request)
        db.flush()
        return request_out(request)


@router.get("/booking-requests", response_model=BookingRequestListOut)
def list_booking_requests(status_filter: str = None, user=Depends(get_current_user)):
    out: List[BookingRequestOut] = []
    failed: List[str] = []
    for campus in CAMPUSES:
        try:
            with campus_session(campus, "replica") as db:
                q = select(BookingRequest).order_by(BookingRequest.request_id.desc())
                if user.role not in ("scheduler", "admin"):
                    q = q.where(BookingRequest.user_id == user.user_id)
                if status_filter:
                    q = q.where(BookingRequest.status == status_filter)
                capacities = dict(db.execute(select(Resource.resource_id, Resource.capacity)).all())
                out.extend(request_out(r, capacities.get(r.resource_id, 0)) for r in db.execute(q).scalars())
        except Exception:
            failed.append(campus.key)
    return BookingRequestListOut(
        results=out, searched_campuses=len(CAMPUSES), failed_campuses=failed, partial_failure=bool(failed)
    )


def _review(request_id_ref: str, decision: str, reviewer, db_override=None) -> BookingRequestOut:
    campus, request_id = request_id_ref
    with campus_session(campus, "primary") as db:
        request = db.get(BookingRequest, request_id, with_for_update=True)
        if request is None:
            raise HTTPException(404, "Booking request not found")
        if request.status != "pending":
            raise HTTPException(409, f"Request already {request.status}")
        if decision == "approved":
            resource = lock_resource(db, campus, request.resource_id)
            if request.expected_attendees > resource.capacity:
                raise HTTPException(409, f"Class of {request.expected_attendees} does not fit in a room seating {resource.capacity}")
            if in_maintenance(db, request.resource_id, request.requested_date):
                raise HTTPException(409, "Resource under maintenance on requested date")
            if conflicting_reservation(db, request.resource_id, request.requested_date, request.start_time, request.end_time):
                raise HTTPException(409, "Conflicting reservation exists for this slot")
            if conflicting_request(db, request.resource_id, request.requested_date, request.start_time, request.end_time, exclude_request=request.request_id):
                raise HTTPException(409, "Another approved request already occupies this slot")
            rival = higher_priority_pending(
                db, request.resource_id, request.requested_date, request.start_time,
                request.end_time, request.expected_attendees, request.request_id,
            )
            if rival is not None:
                raise HTTPException(
                    409,
                    f"Priority: request #{rival.request_id} for the same slot has {rival.expected_attendees} "
                    f"attendees (this one has {request.expected_attendees}). Review it first.",
                )
            db.add(
                Reservation(
                    user_id=request.user_id,
                    resource_id=request.resource_id,
                    campus_id=request.campus_id,
                    reservation_date=request.requested_date,
                    start_time=request.start_time,
                    end_time=request.end_time,
                    status="confirmed",
                    purpose=request.purpose,
                    expected_attendees=request.expected_attendees,
                )
            )
        request.status = decision
        request.reviewed_by = reviewer.user_id
        db.flush()
        return request_out(request, resource.capacity if decision == "approved" else 0)


def _parse_request_ref(ref: str):
    try:
        return campus_from_ref(ref)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/booking-requests/{campus_key}/{request_id}/approve", response_model=BookingRequestOut)
def approve_request(campus_key: str, request_id: int, user=Depends(require_roles("scheduler", "admin"))):
    if campus_key not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus_key}'")
    return _review((CAMPUS_BY_KEY[campus_key], request_id), "approved", user)


@router.post("/booking-requests/{campus_key}/{request_id}/reject", response_model=BookingRequestOut)
def reject_request(campus_key: str, request_id: int, user=Depends(require_roles("scheduler", "admin"))):
    if campus_key not in CAMPUS_BY_KEY:
        raise HTTPException(404, f"Unknown campus '{campus_key}'")
    return _review((CAMPUS_BY_KEY[campus_key], request_id), "rejected", user)
