"""Regenerates the full CampusReserve dataset.

Creates users in the shared auth DB (4 demo accounts + a random population of
students and lecturers), then seeds each campus database with its own resources,
reservations, maintenance records and booking requests - horizontally partitioned
by campus.

Usage (from backend/):  .venv/bin/python ../database/seeds/seed.py
"""
from __future__ import annotations

import datetime as dt
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from sqlalchemy import text  # noqa: E402

from app.auth import hash_password  # noqa: E402
from app.config import CAMPUSES, CAMPUS_BY_KEY  # noqa: E402
from app.database import campus_session, get_auth_engine  # noqa: E402

random.seed(42)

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
ROOM_NAMES = ["Aurora", "Kaleva", "Sampo", "Lumi", "Tähti", "Aalto", "Norppa", "Revontuli", "Pihlaja", "Kuusi"]
EQUIP_NAMES = ["Epson Projector", "Dell Workstation", "Logitech Conference Cam", "Canon Printer", "Lenovo Laptop Cart"]


def campus_label(key: str) -> str:
    return CAMPUS_BY_KEY[key].city if key in CAMPUS_BY_KEY else key.title()


def reset(conn, tables):
    for t in tables:
        conn.execute(text(f"TRUNCATE TABLE {t} CASCADE"))


def seed_users():
    engine = get_auth_engine()
    accounts = []
    with engine.begin() as conn:
        reset(conn, ["users"])
        # demo accounts
        for name, email, role, campus in DEMO_ACCOUNTS:
            accounts.append((name, email, role, campus))
        # realistic population
        used = set(e for _, e, _, _ in accounts)
        population = len(CAMPUSES) * 12  # 120 users spread over all campuses
        for i in range(population):
            fn, ln = random.choice(FIRST), random.choice(LAST)
            role = "student" if i < int(population * 0.75) else "lecturer"
            campus = random.randint(1, len(CAMPUSES))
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
        ids = conn.execute(text("select user_id, role, home_campus_id from users")).all()
    return ids


def seed_campus(campus, user_ids, roles_by_campus, lecturers_by_campus):
    with campus_session(campus, "primary") as db:
        reset(db, ["booking_requests", "maintenance", "reservations", "resources", "resource_types"])
        for name, cat in RESOURCE_TYPES:
            db.execute(text("INSERT INTO resource_types (name, category) VALUES (:n, :c)"), {"n": name, "c": cat})
        type_ids = {r[1]: r[0] for r in db.execute(text("select resource_type_id, name from resource_types")).all()}

        # resources: 2 study, 2 lecture, 2 meeting rooms + 3 equipment = 9 per campus
        resources = []
        for i in range(2):
            resources.append(("Study Room", f"{campus_label(campus.key)} Study Room {campus_label(campus.key)[0]}{i+1}",
                              random.choice([4, 6, 8]), "Floor 1", 30))
        for i in range(2):
            resources.append(("Lecture Room", f"{campus_label(campus.key)} Lecture Hall {i+1}",
                              random.choice([60, 80, 120]), "Floor 2", 25))
        for i in range(2):
            resources.append(("Meeting Room", f"{campus_label(campus.key)} Meeting Room {i+1}",
                              random.choice([8, 10, 12]), "Floor 3", 20))
        for i in range(3):
            resources.append((random.choice(["Projector", "Computer", "Other Equipment"]),
                              f"{campus_label(campus.key)} {random.choice(EQUIP_NAMES)}", 1, "Storage", 15))
        for rtype, name, cap, loc, _ in resources:
            db.execute(
                text("INSERT INTO resources (campus_id, resource_type_id, resource_name, description, capacity, location, status) "
                     "VALUES (:cid, :tid, :n, :d, :cap, :loc, 'available')"),
                {"cid": campus.campus_id, "tid": type_ids[rtype], "n": name,
                 "d": f"{rtype} at {campus.name}", "cap": cap, "loc": loc},
            )
        res_rows = db.execute(text("select resource_id, resource_type_id from resources")).all()
        room_ids = [r[0] for r in res_rows]
        lecture_ids = [r[0] for r in res_rows if r[1] == type_ids["Lecture Room"]]

        campus_user_ids = roles_by_campus.get(campus.campus_id, [])
        if not campus_user_ids:
            campus_user_ids = [r[0] for r in user_ids]

        # reservations: no two confirmed bookings overlap on the same room
        today = dt.date.today()
        taken = set()
        made = 0
        while made < 110:
            rid = random.choice(room_ids)
            day = today + dt.timedelta(days=random.randint(-14, 14))
            start_h = random.choice([8, 9, 10, 11, 13, 14, 15, 16])
            st = dt.time(start_h, 0)
            et = dt.time(start_h + random.choice([1, 2]), 0)
            stt = random.choice(["confirmed"] * 8 + ["cancelled"])
            if (rid, day, st, et) in taken:
                continue
            taken.add((rid, day, st, et))
            made += 1
            db.execute(
                text("INSERT INTO reservations (user_id, resource_id, campus_id, reservation_date, start_time, end_time, status, purpose, expected_attendees) "
                     "VALUES (:u, :r, :c, :d, :s, :e, :st, :p, :a)"),
                {"u": random.choice(campus_user_ids), "r": rid, "c": campus.campus_id, "d": day,
                 "s": st, "e": et, "st": stt,
                 "p": random.choice(["Study session", "Team project", "Lecture", "Exam prep", "Group work"]),
                 "a": random.randint(1, 8)},
            )

        # maintenance 12 per campus
        for _ in range(12):
            rid = random.choice(room_ids)
            sd = today + dt.timedelta(days=random.randint(-7, 21))
            db.execute(
                text("INSERT INTO maintenance (resource_id, campus_id, start_date, end_date, description, status) "
                     "VALUES (:r, :c, :s, :e, :d, :st)"),
                {"r": rid, "c": campus.campus_id, "s": sd, "e": sd + dt.timedelta(days=random.randint(1, 3)),
                 "d": random.choice(["Routine inspection", "Cleaning", "Projector repair", "Network maintenance"]),
                 "st": random.choice(["scheduled", "in_progress", "completed"])},
            )

        # booking requests 15 per campus - only lecturers may request, weekdays only
        lecturers = lecturers_by_campus.get(campus.campus_id) or []
        if not lecturers:
            lecturers = [r[0] for r in user_ids if r[1] == "lecturer"]
        lecture_caps = {
            r[0]: r[1] for r in db.execute(text(
                "select resource_id, capacity from resources where resource_type_id = :t"
            ), {"t": type_ids["Lecture Room"]}).all()
        }
        for _ in range(15):
            rid = random.choice(lecture_ids)
            day = today + dt.timedelta(days=random.randint(1, 30))
            while day.weekday() >= 5:
                day += dt.timedelta(days=1)
            attendees = random.choice([20, 40, 60, 90, 120])
            attendees = min(attendees, lecture_caps.get(rid, attendees))
            db.execute(
                text("INSERT INTO booking_requests (user_id, resource_id, campus_id, requested_date, start_time, end_time, purpose, status, expected_attendees, reviewed_by) "
                     "VALUES (:u, :r, :c, :d, :s, :e, :p, :st, :a, :rev)"),
                {"u": random.choice(lecturers), "r": rid, "c": campus.campus_id, "d": day,
                 "s": dt.time(10, 0), "e": dt.time(12, 0),
                 "p": random.choice(["Data-Intensive Systems lecture", "Guest lecture", "Seminar"]),
                 "st": random.choice(["pending", "pending", "approved", "rejected"]),
                 "a": attendees,
                 "rev": None},
            )


def main():
    print("Seeding shared auth database...")
    users = seed_users()
    roles_by_campus = {}
    lecturers_by_campus = {}
    for uid, role, campus in users:
        roles_by_campus.setdefault(campus, []).append(uid)
        if role == "lecturer":
            lecturers_by_campus.setdefault(campus, []).append(uid)

    for campus in CAMPUSES:
        print(f"Seeding {campus.name}...")
        seed_campus(campus, users, roles_by_campus, lecturers_by_campus)

    print("Waiting for replication...")
    import time; time.sleep(3)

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
    main()
