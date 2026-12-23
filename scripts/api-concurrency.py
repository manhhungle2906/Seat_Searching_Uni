#!/usr/bin/env python3
"""Concurrency check: N parallel bookings for the same slot -> exactly one succeeds."""
import datetime as dt
import json
import random
import sys
import threading
import urllib.error
import urllib.request
import uuid

import os
BASE = os.environ.get("API_BASE", "http://127.0.0.1:8100")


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


def login(email):
    st, res = call("POST", "/api/auth/login", body={"email": email, "password": "demo1234"})
    if st != 200:
        sys.exit(f"login failed for {email}: {res}")
    return res["access_token"]


def main():
    tokens = [login("student@campus.ac.fi"), login("lecturer@campus.ac.fi")]
    # register extra racers
    for i in range(4):
        st, res = call("POST", "/api/auth/register", body={
            "full_name": f"Racer {i}", "email": f"racer_{uuid.uuid4().hex[:8]}@campus.ac.fi",
            "password": "secret123", "home_campus_id": 1})
        if st != 201:
            sys.exit(f"register racer failed: {res}")
        tokens.append(res["access_token"])

    st, search = call("GET", "/api/resources/search?campus=helsinki&resource_type_id=1", tokens[0])
    search = (search or {}).get("results", [])
    if not search:  # be robust if seed data was reset
        st, search = call("GET", "/api/resources/search?campus=all", tokens[0])
        search = (search or {}).get("results", [])
    resource_id = search[0]["resource_id"]
    day = (dt.date.today() + dt.timedelta(days=40 + random.randint(0, 300))).isoformat()
    hour = f"{random.randint(8, 15):02d}"
    body = {"resource_ref": f"helsinki:{resource_id}", "reservation_date": day,
            "start_time": f"{hour}:00:00", "end_time": f"{int(hour) + 1:02d}:00:00", "purpose": "race"}

    results = []
    lock = threading.Lock()
    barrier = threading.Barrier(len(tokens))

    def worker(tok):
        barrier.wait()
        st, res = call("POST", "/api/reservations", tok, body)
        with lock:
            results.append(st)

    threads = [threading.Thread(target=worker, args=(t,)) for t in tokens]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    ok = results.count(201)
    conflicts = results.count(409)
    print("status codes:", sorted(results))
    print(f"successes={ok} conflicts={conflicts} (expected 1 success)")
    sys.exit(0 if ok == 1 else 1)


if __name__ == "__main__":
    main()
