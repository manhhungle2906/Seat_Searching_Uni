"""Deterministic, idempotent demo seed for CampusReserve.

Creates 124 users in the shared auth DB (4 demo accounts + 120 random
students/lecturers) and, for each of the 10 campus databases, 9 resources,
110 reservations, 12 maintenance records and 15 lecture requests.

Only inserts data when a database is empty; never truncates existing user data.
Can also be run manually for troubleshooting:
    docker compose exec init python -c "from database.seeds.seed import seed_all; seed_all(force=True)"
"""
from __future__ import annotations

import datetime as dt
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from sqlalchemy import text  # noqa: E402

from app.auth import hash_password  # noqa: E402
from app.config import CAMPUSES, CAMPUS_BY_KEY  # noqa: E402
from app.database import campus_session, get_auth_engine  # noqa: E402

DEMO_PASSWORD = "demo1234"
DEMO_ACCOUNTS = [
    ("Demo Student", "student@campus.ac.fi", "student", 1),
    ("Demo Lecturer", "lecturer@campus.ac.fi", "lecturer", 1),
    ("Demo Scheduler", "scheduler@campus.ac.fi", "scheduler", 2),
    ("Demo Admin", "admin@campus.ac.fi", "admin", 1),
]

FIRST = ["Aino", "Elias", "Linnea", "Mikael", "Sofia", "Onni", "Emilia", "Väinö", "Helmi", "Otso",
         "Kaisa", "Juhani", "Nea", "Lauri", "Sanni", "Eero", "Tuuli", "Aleksi", "Iida", "Veeti"]
LAST = ["Virtanen", "Korhonen", "Nieminen", "Mäkinen", "Laine", "Heikkilä", "Koskinen", "Järvinen",
        "Lehtonen", "Saarinen"]

RESOURCE_TYPES = [
    ("Study Room", "Room"), ("Lecture Room", "Room"), ("Meeting Room", "Room"),
    ("Projector", "Equipment"), ("Computer", "Equipment"), ("Other Equipment", "Equipment"),
]
EQUIP_NAMES = ["Epson Projector", "Dell Workstation", "Logitech Conference Cam", "Canon Printer", "Lenovo Laptop Cart"]
PURPOSES = ["Study session", "Team project", "Lecture", "Exam prep", "Group work"]
LECTURE_PURPOSES = ["Data-Intensive Systems lecture", "Guest lecture", "Seminar"]
MAINT_DESCRIPTIONS = ["Routine inspection", "Cleaning", "Projector repair", "Network maintenance"]


def campus_label(key: str) -> str:
    return CAMPUS_BY_KEY[key].city if key in CAMPUS_BY_KEY else key.title()


def reset(conn, tables):
    for t in tables:
        conn.execute(text(f"TRUNCATE TABLE {t} CASCADE"))


def seed_users(force: bool = False):
    """Seed the shared auth DB. Returns [(user_id, role, home_campus_id), ...]."""
    rng = random.Random(42)
    engine = get_auth_engine()
    with engine.begin() as conn:
        existing = conn.execute(text("SELECT count(*) FROM users")).scalar()
        if existing and not force:
            return conn.execute(text("SELECT user_id, role, home_campus_id FROM users")).all()
        if force:
            reset(conn, ["users"])

        accounts = list(DEMO_ACCOUNTS)
        used = {e for _, e, _, _ in accounts}
        population = len(CAMPUSES) * 12  # 120 users spread over all campuses
        for i in range(population):
            fn, ln = rng.choice(FIRST), rng.choice(LAST)
            role = "student" if i < int(population * 0.75) else "lecturer"
            campus = rng.randint(1, len(CAMPUSES))
            email = f"{fn.lower()}.{ln.lower()}{i}@campus.ac.fi"
            if email in used:
                continue
            used.add(email)
            accounts.append((f"{fn} {ln}", email, role, campus))

        h = hash_password(DEMO_PASSWORD)
        conn.execute(
            text(
                "INSERT INTO users (full_name, university_email, password_hash, role, home_campus_id) "
                "VALUES (:n, :e, :p, :r, :c)"
            ),
            [{"n": n, "e": e, "p": h, "r": r, "c": c} for n, e, r, c in accounts],
        )
        return conn.execute(text("SELECT user_id, role, home_campus_id FROM users")).all()


def seed_campus(campus, user_ids, roles_by_campus, lecturers_by_campus, force: bool = False):
    with campus_session(campus, "primary") as db:
        existing = db.execute(text("SELECT count(*) FROM resources")).scalar()
        if existing and not force:
            return
        if force:
            reset(db, ["booking_requests", "maintenance", "reservations", "resources", "resource_types"])

        rng = random.Random(1000 + campus.campus_id)
        for name, cat in RESOURCE_TYPES:
            db.execute(text("INSERT INTO resource_types (name, category) VALUES (:n, :c)"), {"n": name, "c": cat})
        type_ids = {r[1]: r[0] for r in db.execute(text("select resource_type_id, name from resource_types")).all()}

        # 2 study rooms, 2 lecture halls, 2 meeting rooms, 3 equipment items = 9 resources
        resources = []
        label = campus_label(campus.key)
        for i in range(2):
            resources.append(("Study Room", f"{label} Study Room {label[0]}{i + 1}",
                              rng.choice([4, 6, 8]), "Floor 1"))
        for i in range(2):
            resources.append(("Lecture Room", f"{label} Lecture Hall {i + 1}",
                              rng.choice([60, 80, 120]), "Floor 2"))
        for i in range(2):
            resources.append(("Meeting Room", f"{label} Meeting Room {i + 1}",
                              rng.choice([8, 10, 12]), "Floor 3"))
        for _ in range(3):
            resources.append((rng.choice(["Projector", "Computer", "Other Equipment"]),
                              f"{label} {rng.choice(EQUIP_NAMES)}", 1, "Storage"))
        for rtype, name, cap, loc in resources:
            db.execute(
                text("INSERT INTO resources (campus_id, resource_type_id, resource_name, description, capacity, location, status) "
                     "VALUES (:cid, :tid, :n, :d, :cap, :loc, 'available')"),
                {"cid": campus.campus_id, "tid": type_ids[rtype], "n": name,
                 "d": f"{rtype} at {campus.name}", "cap": cap, "loc": loc},
            )
        res_rows = db.execute(text("select resource_id, resource_type_id from resources")).all()
        room_ids = [r[0] for r in res_rows]
        lecture_ids = [r[0] for r in res_rows if r[1] == type_ids["Lecture Room"]]

        campus_user_ids = roles_by_campus.get(campus.campus_id, []) or [r[0] for r in user_ids]
        today = dt.date.today()

        # 110 reservations, no two confirmed bookings overlap on the same room
        taken = set()
        made = 0
        attempts = 0
        while made < 110 and attempts < 50000:
            attempts += 1
            rid = rng.choice(room_ids)
            day = today + dt.timedelta(days=rng.randint(-14, 14))
            start_h = rng.choice([8, 9, 10, 11, 13, 14, 15, 16])
            st, et = dt.time(start_h, 0), dt.time(start_h + rng.choice([1, 2]), 0)
            status = rng.choice(["confirmed"] * 8 + ["cancelled"])
            key = (rid, day, st, et)
            if key in taken:
                continue
            taken.add(key)
            made += 1
            db.execute(
                text("INSERT INTO reservations (user_id, resource_id, campus_id, reservation_date, start_time, end_time, status, purpose, expected_attendees) "
                     "VALUES (:u, :r, :c, :d, :s, :e, :st, :p, :a)"),
                {"u": rng.choice(campus_user_ids), "r": rid, "c": campus.campus_id, "d": day,
                 "s": st, "e": et, "st": status, "p": rng.choice(PURPOSES),
                 "a": rng.randint(1, 8)},
            )

        # 12 maintenance records
        for _ in range(12):
            rid = rng.choice(room_ids)
            sd = today + dt.timedelta(days=rng.randint(-7, 21))
            db.execute(
                text("INSERT INTO maintenance (resource_id, campus_id, start_date, end_date, description, status) "
                     "VALUES (:r, :c, :s, :e, :d, :st)"),
                {"r": rid, "c": campus.campus_id, "s": sd,
                 "e": sd + dt.timedelta(days=rng.randint(1, 3)),
                 "d": rng.choice(MAINT_DESCRIPTIONS),
                 "st": rng.choice(["scheduled", "in_progress", "completed"])},
            )

        # 15 booking requests: lecturers only, weekdays only, within capacity
        lecturers = lecturers_by_campus.get(campus.campus_id) or [r[0] for r in user_ids if r[1] == "lecturer"]
        lecture_caps = dict(db.execute(text(
            "select resource_id, capacity from resources where resource_type_id = :t"
        ), {"t": type_ids["Lecture Room"]}).all())
        for _ in range(15):
            rid = rng.choice(lecture_ids)
            day = today + dt.timedelta(days=rng.randint(1, 30))
            while day.weekday() >= 5:
                day += dt.timedelta(days=1)
            attendees = min(rng.choice([20, 40, 60, 90, 120]), lecture_caps.get(rid, 120))
            db.execute(
                text("INSERT INTO booking_requests (user_id, resource_id, campus_id, requested_date, start_time, end_time, purpose, status, expected_attendees, reviewed_by) "
                     "VALUES (:u, :r, :c, :d, :s, :e, :p, :st, :a, :rev)"),
                {"u": rng.choice(lecturers), "r": rid, "c": campus.campus_id, "d": day,
                 "s": dt.time(10, 0), "e": dt.time(12, 0), "p": rng.choice(LECTURE_PURPOSES),
                 "st": rng.choice(["pending", "pending", "approved", "rejected"]),
                 "a": attendees, "rev": None},
            )


def seed_all(force: bool = False):
    """Seed all databases once. Idempotent unless force=True (wipes demo data)."""
    print("Seeding shared auth database...")
    users = seed_users(force=force)
    roles_by_campus, lecturers_by_campus = {}, {}
    for uid, role, campus in users:
        roles_by_campus.setdefault(campus, []).append(uid)
        if role == "lecturer":
            lecturers_by_campus.setdefault(campus, []).append(uid)

    for campus in CAMPUSES:
        print(f"Seeding {campus.name}...")
        seed_campus(campus, users, roles_by_campus, lecturers_by_campus, force=force)

    print("Waiting for replication to catch up...")
    time.sleep(3)

    totals = {}
    for campus in CAMPUSES:
        with campus_session(campus, "primary") as db:
            totals[campus.key] = {
                t: db.execute(text(f"select count(*) from {t}")).scalar()
                for t in ["resources", "reservations", "maintenance", "booking_requests"]
            }
    print("Primary counts:", totals)
    print(f"Users: {len(users)}   Demo password: {DEMO_PASSWORD}")
    print("Done.")


if __name__ == "__main__":
    force = "--force" in sys.argv
    if force:
        print("WARNING: --force will delete all existing data in the demo databases")
    seed_all(force=force)
