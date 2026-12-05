"""The calls table: one row per call, whatever the channel.

channel: phone (Twilio), browser ("talk now" in the app) or rehearsal (an AI buyer on the other end).
to_number is where a phone call actually rang (your own phone in test mode); real_to_number is the contact's.
transcript is a list of {who: "agent" | "them", text, t (seconds from the start)}.
"""

SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
    id                  TEXT PRIMARY KEY,
    owner_id            TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    contact_id          TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    channel             TEXT NOT NULL CHECK (channel IN ('phone', 'browser', 'rehearsal')),
    status              TEXT NOT NULL DEFAULT 'queued'
                        CHECK (status IN ('queued', 'ringing', 'in_progress', 'completed', 'failed', 'no_answer')),
    test_mode           BOOLEAN NOT NULL DEFAULT TRUE,
    to_number           TEXT NOT NULL DEFAULT '',
    real_to_number      TEXT NOT NULL DEFAULT '',
    persona             TEXT NOT NULL DEFAULT '',   -- rehearsal: which AI buyer
    language            TEXT NOT NULL DEFAULT '',
    voice               TEXT NOT NULL DEFAULT '',
    model               TEXT NOT NULL DEFAULT '',
    twilio_sid          TEXT UNIQUE,
    stream_token        TEXT,                       -- the per-call secret the media stream must present
    started_at          TIMESTAMPTZ,
    ended_at            TIMESTAMPTZ,
    duration_s          INTEGER,
    transcript          JSONB NOT NULL DEFAULT '[]'::jsonb,
    notes               JSONB NOT NULL DEFAULT '[]'::jsonb,   -- facts the agent noted during the call
    summary             TEXT NOT NULL DEFAULT '',
    summary_zh          TEXT NOT NULL DEFAULT '',
    outcome             TEXT NOT NULL DEFAULT '',
    briefing_lesson_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    learned             JSONB NOT NULL DEFAULT '{}'::jsonb,
    meeting_id          TEXT REFERENCES meetings(id) ON DELETE SET NULL,
    error               TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS calls_contact_idx ON calls(owner_id, contact_id, created_at);
CREATE INDEX IF NOT EXISTS calls_owner_idx ON calls(owner_id, created_at);
-- after the call (Card 4.7)
ALTER TABLE calls ADD COLUMN IF NOT EXISTS follow_up_id TEXT REFERENCES messages(id) ON DELETE SET NULL;
ALTER TABLE calls ADD COLUMN IF NOT EXISTS next_step TEXT NOT NULL DEFAULT '';
ALTER TABLE calls ADD COLUMN IF NOT EXISTS next_step_zh TEXT NOT NULL DEFAULT '';
ALTER TABLE calls ADD COLUMN IF NOT EXISTS to_confirm JSONB NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE calls ADD COLUMN IF NOT EXISTS processed_at TIMESTAMPTZ;
ALTER TABLE calls ADD COLUMN IF NOT EXISTS after_error TEXT;
"""
