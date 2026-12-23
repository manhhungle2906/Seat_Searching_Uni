-- Adds expected attendees to reservations and booking requests so the backend
-- can enforce expected_attendees <= resource capacity.
ALTER TABLE reservations
    ADD COLUMN IF NOT EXISTS expected_attendees INTEGER NOT NULL DEFAULT 0;

ALTER TABLE booking_requests
    ADD COLUMN IF NOT EXISTS expected_attendees INTEGER NOT NULL DEFAULT 0;
