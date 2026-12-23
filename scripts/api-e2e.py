#!/usr/bin/env python3
"""End-to-end API verification against the running stack (no pytest needed)."""
import datetime as dt
import json
import sys
import urllib.error
import urllib.request

import os
BASE = os.environ.get("API_BASE", "http://127.0.0.1:8100")
FAILS = []


def call(method, path, token=None, body=None):
    req = urllib.request.Request(BASE + path, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(req, data) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        return e.code, (json.loads(raw) if raw else None)


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  {extra}" if extra else ""))
    if not cond:
        FAILS.append(name)


def main():
    stamp = int(dt.datetime.now().timestamp())
    # ---- log in the four demo roles, then prove public registration is student-only ----
    tokens = {}
    for role in ("student", "lecturer", "scheduler", "admin"):
        st, res = call("POST", "/api/auth/login", body={"email": f"{role}@campus.ac.fi", "password": "demo1234"})
        check(f"login {role}", st == 200, str(res)[:120])
        tokens[role] = res["access_token"] if st == 200 else None

    st, res = call("POST", "/api/auth/register", body={
        "full_name": "Escalate", "email": f"escalate_{stamp}@campus.ac.fi",
        "password": "secret123", "role": "admin", "home_campus_id": 1})
    check("public register cannot self-assign admin", st == 201 and res["user"]["role"] == "student",
          str(res)[:120])

    st, me = call("GET", "/api/auth/me", tokens["student"])
    check("auth/me returns student", st == 200 and me["role"] == "student")

    st, _ = call("POST", "/api/auth/login", body={"email": "nobody@campus.ac.fi", "password": "x"})
    check("login wrong user -> 401", st == 401)

    # ---- campuses ----
    st, campuses = call("GET", "/api/campuses")
    check("ten campuses listed", st == 200 and len(campuses) == 10
          and sum(1 for c in campuses if c["replicated"]) == 3)

    # ---- admin creates a resource in Helsinki primary ----
    st, rtype = call("GET", "/api/resource-types?campus=helsinki", tokens["admin"])
    check("resource types readable from replica", st == 200 and len(rtype) > 0, str(rtype)[:100])

    st, res = call("POST", f"/api/admin/resources?campus_key=helsinki", tokens["admin"], body={
        "resource_type_id": rtype[0]["resource_type_id"], "resource_name": f"E2E Room {stamp}",
        "description": "e2e", "capacity": 20, "location": "Bldg A"})
    check("admin creates Helsinki resource", st == 201, str(res)[:150])
    hel_resource = res.get("resource_id") if st == 201 else None

    st, _ = call("POST", f"/api/admin/resources?campus_key=helsinki", tokens["student"], body={
        "resource_type_id": rtype[0]["resource_type_id"], "resource_name": "nope"})
    check("student cannot create resource -> 403", st == 403)

    st, _ = call("POST", "/api/admin/resources?campus_key=tampere", tokens["admin"], body={
        "resource_type_id": rtype[0]["resource_type_id"], "resource_name": "cross campus"})
    check("admin blocked on non-home campus -> 403", st == 403)

    # ---- partition check: resource only in Helsinki DB ----
    st, search_all = call("GET", "/api/resources/search?campus=all", tokens["student"])
    search_all = (search_all or {}).get("results", [])
    check("scatter-gather search spans campuses", st == 200
          and len({r["campus_key"] for r in search_all}) == 10, f"{len(search_all)} rows")
    st, search_tam = call("GET", "/api/resources/search?campus=tampere", tokens["student"])
    search_tam = (search_tam or {}).get("results", [])
    names = [r["resource_name"] for r in search_all]
    check("search all campuses includes new resource", f"E2E Room {stamp}" in names)
    check("search tampere excludes Helsinki resource", f"E2E Room {stamp}" not in [r["resource_name"] for r in search_tam])

    # ---- student books, then overlapping booking must fail ----
    tomorrow = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    booking = {"resource_ref": f"helsinki:{hel_resource}", "reservation_date": tomorrow,
               "start_time": "10:00:00", "end_time": "11:00:00", "purpose": "study"}
    st, r1 = call("POST", "/api/reservations", tokens["student"], booking)
    check("first reservation succeeds", st == 201, str(r1)[:150])
    st, r2 = call("POST", "/api/reservations", tokens["lecturer"], booking)
    check("overlapping reservation rejected -> 409", st == 409, str(r2)[:120])
    st, r3 = call("POST", "/api/reservations", tokens["lecturer"], {**booking, "start_time": "11:00:00", "end_time": "12:00:00"})
    check("non-overlapping reservation succeeds", st == 201)

    # ---- student cancels own reservation ----
    if r1:
        st, _ = call("POST", f"/api/reservations/helsinki/{r1['reservation_id']}/cancel", tokens["student"])
        check("student cancels own reservation", st == 200)
        st, _ = call("POST", f"/api/reservations/helsinki/{r1['reservation_id']}/cancel", tokens["student"])
        check("double cancel -> 409", st == 409)

    # ---- lecturer request + scheduler approval ----
    req_body = {"resource_ref": f"helsinki:{hel_resource}", "requested_date": tomorrow,
                "start_time": "14:00:00", "end_time": "15:00:00", "purpose": "lecture"}
    st, breq = call("POST", "/api/booking-requests", tokens["lecturer"], req_body)
    check("lecturer creates booking request", st == 201, str(breq)[:150])
    st, _ = call("POST", "/api/booking-requests", tokens["student"], req_body)
    check("student cannot create booking request -> 403", st == 403)
    if breq:
        st, _ = call("POST", f"/api/booking-requests/helsinki/{breq['request_id']}/approve", tokens["lecturer"])
        check("lecturer cannot approve -> 403", st == 403)
        st, approved = call("POST", f"/api/booking-requests/helsinki/{breq['request_id']}/approve", tokens["scheduler"])
        check("scheduler approves request", st == 200 and approved["status"] == "approved", str(approved)[:120])

    # ---- replication status + databases ----
    st, repl = call("GET", "/api/system/replication-status", tokens["admin"])
    replicated = [r for r in repl] if st != 200 else [r for r in repl if r.get("replicated")]
    check("replication status streaming for every replicated campus",
          st == 200 and len(repl) == 10 and all(r["state"] == "streaming" for r in replicated), str(repl)[:200])
    st, dbs = call("GET", "/api/system/databases", tokens["admin"])
    check("ten campus database instances reported",
          st == 200 and len(dbs) == 10 and all(
              d["primary"]["status"] == "up" and (d["replica"] is None or d["replica"]["status"] == "up")
              for d in dbs))

    print(f"\n{'ALL PASSED' if not FAILS else str(len(FAILS)) + ' FAILED: ' + ', '.join(FAILS)}")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
