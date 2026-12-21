-- Shared identity database schema (applied to db-shared-auth).
CREATE TABLE IF NOT EXISTS users (
    user_id          SERIAL PRIMARY KEY,
    full_name        VARCHAR(150) NOT NULL,
    university_email VARCHAR(200) NOT NULL UNIQUE,
    password_hash    VARCHAR(255) NOT NULL,
    role             VARCHAR(40)  NOT NULL CHECK (role IN ('student','lecturer','scheduler','admin')),
    home_campus_id   INTEGER      NOT NULL,
    is_active        BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ  NOT NULL DEFAULT now()
);
