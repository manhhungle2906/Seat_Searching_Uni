-- Small probe table used by the database-lab demonstration endpoints.
-- Applied to every campus database about the same way.
CREATE TABLE IF NOT EXISTS demo_probes (
    probe_id   VARCHAR(80) PRIMARY KEY,
    campus_id  INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
