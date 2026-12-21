-- Campus database schema (applied identically to campus_helsinki, campus_tampere, campus_turku).
CREATE TABLE IF NOT EXISTS resource_types (
    resource_type_id SERIAL PRIMARY KEY,
    name             VARCHAR(80) NOT NULL UNIQUE,
    category         VARCHAR(80) NOT NULL
);

CREATE TABLE IF NOT EXISTS resources (
    resource_id      SERIAL PRIMARY KEY,
    campus_id        INTEGER NOT NULL,
    resource_type_id INTEGER NOT NULL REFERENCES resource_types(resource_type_id),
    resource_name    VARCHAR(150) NOT NULL,
    description      TEXT NOT NULL DEFAULT '',
    capacity         INTEGER NOT NULL DEFAULT 0,
    location         VARCHAR(150) NOT NULL DEFAULT '',
    status           VARCHAR(30) NOT NULL DEFAULT 'available',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_resources_campus ON resources(campus_id);

CREATE TABLE IF NOT EXISTS reservations (
    reservation_id   SERIAL PRIMARY KEY,
    user_id          INTEGER NOT NULL,
    resource_id      INTEGER NOT NULL REFERENCES resources(resource_id),
    campus_id        INTEGER NOT NULL,
    reservation_date DATE NOT NULL,
    start_time       TIME NOT NULL,
    end_time         TIME NOT NULL,
    status           VARCHAR(30) NOT NULL DEFAULT 'confirmed',
    purpose          VARCHAR(255) NOT NULL DEFAULT '',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (end_time > start_time)
);
CREATE INDEX IF NOT EXISTS ix_reservations_resource ON reservations(resource_id);
CREATE INDEX IF NOT EXISTS ix_reservations_user ON reservations(user_id);

-- Defense in depth: a partial exclusion-style unique index is not possible for
-- arbitrary overlaps with a plain index, so the backend serializes bookings with
-- SELECT ... FOR UPDATE on the resource row inside a transaction.
CREATE TABLE IF NOT EXISTS maintenance (
    maintenance_id SERIAL PRIMARY KEY,
    resource_id    INTEGER NOT NULL REFERENCES resources(resource_id),
    campus_id      INTEGER NOT NULL,
    start_date     DATE NOT NULL,
    end_date       DATE NOT NULL,
    description    TEXT NOT NULL DEFAULT '',
    status         VARCHAR(30) NOT NULL DEFAULT 'scheduled',
    CHECK (end_date >= start_date)
);
CREATE INDEX IF NOT EXISTS ix_maintenance_resource ON maintenance(resource_id);

CREATE TABLE IF NOT EXISTS booking_requests (
    request_id     SERIAL PRIMARY KEY,
    user_id        INTEGER NOT NULL,
    resource_id    INTEGER NOT NULL REFERENCES resources(resource_id),
    campus_id      INTEGER NOT NULL,
    requested_date DATE NOT NULL,
    start_time     TIME NOT NULL,
    end_time       TIME NOT NULL,
    purpose        VARCHAR(255) NOT NULL DEFAULT '',
    status         VARCHAR(30) NOT NULL DEFAULT 'pending',
    reviewed_by    INTEGER,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (end_time > start_time)
);
CREATE INDEX IF NOT EXISTS ix_booking_requests_resource ON booking_requests(resource_id);
