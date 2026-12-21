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


def _register(role: str, campus: int = 1) -> str:
    email = f"pytest_{role}_{TAG}@campus.ac.fi"
    r = requests.post(
        f"{BASE}/api/auth/register",
        json={"full_name": f"Pytest {role}", "email": email, "password": "secret123",
              "role": role, "home_campus_id": campus},
        timeout=10,
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def tokens():
    return {
        role: _register(role)
        for role in ("student", "lecturer", "scheduler", "admin")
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
    r = requests.post(f"{BASE}/api/booking-requests", headers=_h(tokens["student"]),
                      json={"resource_ref": f"helsinki:{helsinki_resource['resource_id']}",
                            "requested_date": str(dt.date.today() + dt.timedelta(days=5)),
                            "start_time": "09:00:00", "end_time": "10:00:00"}, timeout=10)
    assert r.status_code == 403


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
    all_ = requests.get(f"{BASE}/api/resources/search?campus=all", headers=_h(tokens["student"]), timeout=10).json()
    tam = requests.get(f"{BASE}/api/resources/search?campus=tampere", headers=_h(tokens["student"]), timeout=10).json()
    assert name in {r["resource_name"] for r in all_}
    assert name not in {r["resource_name"] for r in tam}


def test_partitioning_proof_endpoint(tokens):
    r = requests.get(f"{BASE}/api/system/partitioning-proof?campus_key=turku",
                     headers=_h(tokens["student"]), timeout=10)
    assert r.status_code == 200
    body = r.json()
    assert body["horizontally_partitioned"] is True
    assert body["found_in"]["turku"] == 1


def test_replication_proof_endpoint(tokens):
    r = requests.get(f"{BASE}/api/system/replication-proof?campus_key=helsinki",
                     headers=_h(tokens["student"]), timeout=15)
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
    day = str(dt.date.today() + dt.timedelta(days=90 + int(TAG, 16) % 200))
    created = requests.post(f"{BASE}/api/booking-requests", headers=_h(tokens["lecturer"]),
                            json={"resource_ref": f"helsinki:{helsinki_resource['resource_id']}",
                                  "requested_date": day, "start_time": "14:00:00",
                                  "end_time": "15:00:00", "purpose": "pytest lecture"}, timeout=10)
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
                                headers=_h(tokens["scheduler"]), timeout=10).json()
    assert any(r["resource_id"] == helsinki_resource["resource_id"] and r["reservation_date"] == day
               for r in reservations)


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
