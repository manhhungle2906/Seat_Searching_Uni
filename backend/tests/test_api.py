"""Automated backend tests.

Run against the live stack:
    cd backend && .venv/bin/pytest -q

Requires the Docker stack (databases + API) to be running. Set API_BASE to target
another address (default http://127.0.0.1:8100).
"""
from __future__ import annotations

import datetime as dt
import os
import uuid

import pytest
import requests

BASE = os.environ.get("API_BASE", "http://127.0.0.1:8100")
TAG = uuid.uuid4().hex[:6]


def _login(email: str, password: str = "demo1234") -> str:
    r = requests.post(f"{BASE}/api/auth/login", json={"email": email, "password": password}, timeout=10)
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _register_student(campus: int = 1) -> str:
    email = f"pytest_student_{TAG}@campus.ac.fi"
    r = requests.post(
        f"{BASE}/api/auth/register",
        json={"full_name": "Pytest Student", "email": email, "password": "secret123",
              "home_campus_id": campus},
        timeout=10,
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _next_weekday(min_days: int = 1) -> dt.date:
    day = dt.date.today() + dt.timedelta(days=min_days)
    while day.weekday() >= 5:
        day += dt.timedelta(days=1)
    return day


@pytest.fixture(scope="session")
def tokens():
    # Demo accounts provide the privileged roles; public registration is student-only.
    return {
        "student": _login("student@campus.ac.fi"),
        "lecturer": _login("lecturer@campus.ac.fi"),
        "scheduler": _login("scheduler@campus.ac.fi"),
        "admin": _login("admin@campus.ac.fi"),
    }


@pytest.fixture(scope="session")
def helsinki_resource(tokens):
    """A dedicated resource so tests never collide with seeded data."""
    rt = requests.get(f"{BASE}/api/resource-types?campus=helsinki", headers=_h(tokens["admin"]), timeout=10).json()
    study_room = next(t for t in rt if t["name"] == "Study Room")
    r = requests.post(
        f"{BASE}/api/admin/resources?campus_key=helsinki",
        headers=_h(tokens["admin"]),
        json={"resource_type_id": study_room["resource_type_id"],
              "resource_name": f"Pytest Room {TAG}", "capacity": 12, "location": "Test wing"},
        timeout=10,
    )
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------- authentication


def test_login_returns_token():
    r = requests.post(f"{BASE}/api/auth/login",
                      json={"email": "student@campus.ac.fi", "password": "demo1234"}, timeout=10)
    assert r.status_code == 200
    assert r.json()["user"]["role"] == "student"


def test_login_wrong_password():
    r = requests.post(f"{BASE}/api/auth/login",
                      json={"email": "student@campus.ac.fi", "password": "wrong"}, timeout=10)
    assert r.status_code == 401


def test_me_requires_auth():
    assert requests.get(f"{BASE}/api/auth/me", timeout=10).status_code == 401


def test_me_returns_current_user(tokens):
    r = requests.get(f"{BASE}/api/auth/me", headers=_h(tokens["scheduler"]), timeout=10)
    assert r.status_code == 200 and r.json()["role"] == "scheduler"


# ---------------------------------------------------------------- authorization


def test_student_cannot_create_resource(tokens):
    r = requests.post(f"{BASE}/api/admin/resources?campus_key=helsinki", headers=_h(tokens["student"]),
                      json={"resource_type_id": 1, "resource_name": "nope"}, timeout=10)
    assert r.status_code == 403


def test_admin_cannot_manage_other_campus(tokens):
    r = requests.post(f"{BASE}/api/admin/resources?campus_key=tampere", headers=_h(tokens["admin"]),
                      json={"resource_type_id": 1, "resource_name": "cross"}, timeout=10)
    assert r.status_code == 403


def test_student_cannot_create_booking_request(tokens, helsinki_resource):
    day = _next_weekday(5)
    r = requests.post(f"{BASE}/api/booking-requests", headers=_h(tokens["student"]),
                      json={"resource_ref": f"helsinki:{helsinki_resource['resource_id']}",
                            "requested_date": str(day),
                            "start_time": "09:00:00", "end_time": "10:00:00"}, timeout=10)
    assert r.status_code == 403


# ---------------------------------------------------------------- security: privilege escalation


def test_public_register_cannot_choose_admin_role():
    email = f"escalate_{TAG}@campus.ac.fi"
    r = requests.post(f"{BASE}/api/auth/register",
                      json={"full_name": "Escalation Attempt", "email": email, "password": "secret123",
                            "role": "admin", "home_campus_id": 1}, timeout=10)
    # The public endpoint must never grant admin, even if the field is sent.
    assert r.status_code == 201
    assert r.json()["user"]["role"] == "student"


def test_public_register_defaults_to_student():
    r = requests.post(f"{BASE}/api/auth/register",
                      json={"full_name": "Plain User", "email": f"plain_{TAG}@campus.ac.fi",
                            "password": "secret123"}, timeout=10)
    assert r.status_code == 201 and r.json()["user"]["role"] == "student"


def test_only_admin_can_create_staff(tokens):
    body = {"full_name": "New Scheduler", "email": f"staff_{TAG}@campus.ac.fi",
            "password": "secret123", "role": "scheduler", "home_campus_id": 1}
    forbidden = requests.post(f"{BASE}/api/auth/staff", headers=_h(tokens["scheduler"]), json=body, timeout=10)
    assert forbidden.status_code == 403
    allowed = requests.post(f"{BASE}/api/auth/staff", headers=_h(tokens["admin"]), json=body, timeout=10)
    assert allowed.status_code == 201 and allowed.json()["role"] == "scheduler"


def test_admin_cannot_create_staff_on_other_campus(tokens):
    r = requests.post(f"{BASE}/api/auth/staff", headers=_h(tokens["admin"]),
                      json={"full_name": "Foreign Scheduler", "email": f"foreign_{TAG}@campus.ac.fi",
                            "password": "secret123", "role": "scheduler", "home_campus_id": 2}, timeout=10)
    assert r.status_code == 403


def test_admin_cannot_create_another_admin(tokens):
    r = requests.post(f"{BASE}/api/auth/staff", headers=_h(tokens["admin"]),
                      json={"full_name": "Second Admin", "email": f"admin2_{TAG}@campus.ac.fi",
                            "password": "secret123", "role": "admin", "home_campus_id": 1}, timeout=10)
    assert r.status_code == 403


def _lecture_room(tokens) -> dict:
    found = requests.get(f"{BASE}/api/resources/search?campus=helsinki",
                         headers=_h(tokens["student"]), timeout=10).json()["results"]
    halls = [r for r in found if "Lecture Hall" in r["resource_name"]]
    assert halls, "seed must provide Helsinki lecture rooms"
    return halls[0]


def test_student_cannot_book_lecture_room_directly(tokens):
    room = _lecture_room(tokens)
    r = requests.post(f"{BASE}/api/reservations", headers=_h(tokens["student"]),
                      json={"resource_ref": f"helsinki:{room['resource_id']}",
                            "reservation_date": str(_next_weekday(200)),
                            "start_time": "08:00:00", "end_time": "09:00:00",
                            "expected_attendees": 5}, timeout=10)
    assert r.status_code == 403
    assert "scheduling team" in r.json()["detail"]


def test_booking_request_rejects_end_before_start(tokens):
    room = _lecture_room(tokens)
    r = requests.post(f"{BASE}/api/booking-requests", headers=_h(tokens["lecturer"]),
                      json={"resource_ref": f"helsinki:{room['resource_id']}",
                            "requested_date": str(_next_weekday(210)),
                            "start_time": "15:00:00", "end_time": "14:00:00",
                            "expected_attendees": 10}, timeout=10)
    assert r.status_code == 422  # rejected by the shared schema validator


def test_maintenance_cannot_overlap_confirmed_reservation(tokens, helsinki_resource):
    day = _next_weekday(230)
    booked = requests.post(f"{BASE}/api/reservations", headers=_h(tokens["student"]),
                           json={"resource_ref": f"helsinki:{helsinki_resource['resource_id']}",
                                 "reservation_date": str(day),
                                 "start_time": "09:00:00", "end_time": "10:00:00"}, timeout=10)
    assert booked.status_code == 201
    clash = requests.post(f"{BASE}/api/maintenance", headers=_h(tokens["admin"]),
                          json={"resource_ref": f"helsinki:{helsinki_resource['resource_id']}",
                                "start_date": str(day), "end_date": str(day),
                                "description": "conflicting repair"}, timeout=10)
    assert clash.status_code == 409
    requests.post(f"{BASE}/api/reservations/helsinki/{booked.json()['reservation_id']}/cancel",
                  headers=_h(tokens["student"]), timeout=10)


def test_search_reports_partial_failure_field(tokens):
    body = requests.get(f"{BASE}/api/resources/search?campus=all",
                        headers=_h(tokens["student"]), timeout=10).json()
    assert body["searched_campuses"] == 10
    assert body["partial_failure"] is False and body["failed_campuses"] == []


# ---------------------------------------------------------------- routing / partitioning


def test_three_campuses():
    r = requests.get(f"{BASE}/api/campuses", timeout=10)
    assert r.status_code == 200
    keys = {c["key"] for c in r.json()}
    assert {"helsinki", "tampere", "turku"} <= keys
    assert len(keys) == 10
    assert sum(1 for c in r.json() if c["replicated"]) == 3


def test_search_is_partitioned(tokens, helsinki_resource):
    name = helsinki_resource["resource_name"]
    all_ = requests.get(f"{BASE}/api/resources/search?campus=all", headers=_h(tokens["student"]), timeout=10).json()["results"]
    tam = requests.get(f"{BASE}/api/resources/search?campus=tampere", headers=_h(tokens["student"]), timeout=10).json()["results"]
    assert name in {r["resource_name"] for r in all_}
    assert name not in {r["resource_name"] for r in tam}


def test_partitioning_proof_endpoint(tokens):
    r = requests.post(f"{BASE}/api/system/partitioning-proof?campus_key=turku",
                     headers=_h(tokens["scheduler"]), timeout=10)
    assert r.status_code == 200
    body = r.json()
    assert body["horizontally_partitioned"] is True
    assert body["found_in"]["turku"] == 1


def test_proof_endpoints_require_privileged_role(tokens):
    # They write a probe row, so a student (and an anonymous caller) must be refused.
    r = requests.post(f"{BASE}/api/system/partitioning-proof?campus_key=turku",
                      headers=_h(tokens["student"]), timeout=10)
    assert r.status_code == 403
    assert requests.post(f"{BASE}/api/system/replication-proof", timeout=10).status_code == 401


def test_replication_proof_endpoint(tokens):
    r = requests.post(f"{BASE}/api/system/replication-proof?campus_key=helsinki",
                     headers=_h(tokens["admin"]), timeout=15)
    assert r.status_code == 200
    body = r.json()
    assert body["visible_on_primary"] and body["visible_on_replica"]
    assert body["replicated"] is True


# ---------------------------------------------------------------- reservations


@pytest.fixture(scope="session")
def booking_slot():
    day = dt.date.today() + dt.timedelta(days=60 + int(TAG, 16) % 200)
    return {"date": str(day), "start": "08:00:00", "end": "09:00:00"}


def test_create_reservation(tokens, helsinki_resource, booking_slot):
    r = requests.post(f"{BASE}/api/reservations", headers=_h(tokens["student"]),
                      json={"resource_ref": f"helsinki:{helsinki_resource['resource_id']}",
                            "reservation_date": booking_slot["date"],
                            "start_time": booking_slot["start"], "end_time": booking_slot["end"],
                            "purpose": "pytest"}, timeout=10)
    assert r.status_code == 201, r.text
    pytest.reservation_id = r.json()["reservation_id"]


def test_overlapping_reservation_rejected(tokens, helsinki_resource, booking_slot):
    r = requests.post(f"{BASE}/api/reservations", headers=_h(tokens["lecturer"]),
                      json={"resource_ref": f"helsinki:{helsinki_resource['resource_id']}",
                            "reservation_date": booking_slot["date"],
                            "start_time": "08:30:00", "end_time": "09:30:00"}, timeout=10)
    assert r.status_code == 409


def test_reservation_over_capacity_rejected(tokens, helsinki_resource):
    # helsinki_resource seats 12 in the fixture; ask for 99 people.
    day = _next_weekday(120)
    r = requests.post(f"{BASE}/api/reservations", headers=_h(tokens["student"]),
                      json={"resource_ref": f"helsinki:{helsinki_resource['resource_id']}",
                            "reservation_date": str(day),
                            "start_time": "09:00:00", "end_time": "10:00:00",
                            "expected_attendees": 99}, timeout=10)
    assert r.status_code == 409
    assert "seats" in r.json()["detail"]


def test_availability_reads_primary(tokens, helsinki_resource, booking_slot):
    r = requests.get(
        f"{BASE}/api/resources/helsinki/{helsinki_resource['resource_id']}/availability",
        headers=_h(tokens["student"]),
        params={"reservation_date": booking_slot["date"], "start_time": "08:30:00", "end_time": "09:30:00"},
        timeout=10,
    )
    assert r.status_code == 200
    assert r.json()["available"] is False and r.json()["checked_on"] == "primary"


def test_cancel_own_reservation(tokens):
    r = requests.post(f"{BASE}/api/reservations/helsinki/{pytest.reservation_id}/cancel",
                      headers=_h(tokens["student"]), timeout=10)
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    again = requests.post(f"{BASE}/api/reservations/helsinki/{pytest.reservation_id}/cancel",
                          headers=_h(tokens["student"]), timeout=10)
    assert again.status_code == 409


# ---------------------------------------------------------------- scheduling workflow


def test_booking_request_approval_flow(tokens, helsinki_resource):
    day = str(_next_weekday(90 + int(TAG, 16) % 200))
    created = requests.post(f"{BASE}/api/booking-requests", headers=_h(tokens["lecturer"]),
                            json={"resource_ref": f"helsinki:{helsinki_resource['resource_id']}",
                                  "requested_date": day, "start_time": "14:00:00",
                                  "end_time": "15:00:00", "purpose": "pytest lecture",
                                  "expected_attendees": 10}, timeout=10)
    assert created.status_code == 201, created.text
    rid = created.json()["request_id"]

    forbidden = requests.post(f"{BASE}/api/booking-requests/helsinki/{rid}/approve",
                              headers=_h(tokens["lecturer"]), timeout=10)
    assert forbidden.status_code == 403

    approved = requests.post(f"{BASE}/api/booking-requests/helsinki/{rid}/approve",
                             headers=_h(tokens["scheduler"]), timeout=10)
    assert approved.status_code == 200 and approved.json()["status"] == "approved"

    # Approval must create a real reservation on that campus primary.
    reservations = requests.get(f"{BASE}/api/reservations?campus=helsinki&all_users=true",
                                headers=_h(tokens["scheduler"]), timeout=10).json()["results"]
    assert any(r["resource_id"] == helsinki_resource["resource_id"] and r["reservation_date"] == day
               for r in reservations)

def test_request_on_weekend_rejected(tokens, helsinki_resource):
    saturday = dt.date.today() + dt.timedelta(days=1)
    while saturday.weekday() != 5:
        saturday += dt.timedelta(days=1)
    r = requests.post(f"{BASE}/api/booking-requests", headers=_h(tokens["lecturer"]),
                      json={"resource_ref": f"helsinki:{helsinki_resource['resource_id']}",
                            "requested_date": str(saturday), "start_time": "10:00:00",
                            "end_time": "11:00:00", "expected_attendees": 5}, timeout=10)
    assert r.status_code == 400 and "Monday to Friday" in r.json()["detail"]


def test_request_over_capacity_rejected(tokens, helsinki_resource):
    day = str(_next_weekday(150))
    r = requests.post(f"{BASE}/api/booking-requests", headers=_h(tokens["lecturer"]),
                      json={"resource_ref": f"helsinki:{helsinki_resource['resource_id']}",
                            "requested_date": day, "start_time": "10:00:00",
                            "end_time": "11:00:00", "expected_attendees": 99}, timeout=10)
    assert r.status_code == 409


def test_priority_blocks_smaller_request(tokens, helsinki_resource):
    """A bigger class for the same slot must be reviewed before a smaller one."""
    day = str(_next_weekday(170))
    base = {"resource_ref": f"helsinki:{helsinki_resource['resource_id']}",
            "requested_date": day, "start_time": "11:00:00", "end_time": "12:00:00"}
    small = requests.post(f"{BASE}/api/booking-requests", headers=_h(tokens["lecturer"]),
                          json={**base, "expected_attendees": 3}, timeout=10)
    large = requests.post(f"{BASE}/api/booking-requests", headers=_h(tokens["lecturer"]),
                          json={**base, "expected_attendees": 11}, timeout=10)
    assert small.status_code == 201 and large.status_code == 201
    blocked = requests.post(f"{BASE}/api/booking-requests/helsinki/{small.json()['request_id']}/approve",
                            headers=_h(tokens["scheduler"]), timeout=10)
    assert blocked.status_code == 409 and "Priority" in blocked.json()["detail"]
    ok = requests.post(f"{BASE}/api/booking-requests/helsinki/{large.json()['request_id']}/approve",
                       headers=_h(tokens["scheduler"]), timeout=10)
    assert ok.status_code == 200
    # Once the big class is approved, the small one can no longer take the slot.
    clash = requests.post(f"{BASE}/api/booking-requests/helsinki/{small.json()['request_id']}/approve",
                          headers=_h(tokens["scheduler"]), timeout=10)
    assert clash.status_code == 409


# ---------------------------------------------------------------- system / replication


def test_replication_status_streaming(tokens):
    r = requests.get(f"{BASE}/api/system/replication-status", headers=_h(tokens["admin"]), timeout=10)
    assert r.status_code == 200
    rows = r.json()
    assert len(rows) == 10
    replicated = [row for row in rows if row["replicated"]]
    assert len(replicated) == 3
    assert all(row["state"] == "streaming" and row["sync_state"] == "async" for row in replicated)
    assert all(row["primary"] == "up" for row in rows)


def test_databases_health(tokens):
    r = requests.get(f"{BASE}/api/system/databases", headers=_h(tokens["admin"]), timeout=10)
    rows = r.json()
    assert len(rows) == 10
    assert all(d["primary"]["status"] == "up" for d in rows)
    assert all(d["replica"]["status"] == "up" for d in rows if d["replicated"])
    assert all(d["replica"] is None for d in rows if not d["replicated"])
