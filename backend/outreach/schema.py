"""Outreach tables.

messages:        every email in a thread with a contact, ours (out) and theirs (in), with translations,
                 the reply classification, and which playbook lessons shaped it.
do_not_contact:  addresses that said stop (or that the owner blocked). Nothing is ever sent to them.
"""

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id            TEXT PRIMARY KEY,
    owner_id      TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    contact_id    TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    direction     TEXT NOT NULL CHECK (direction IN ('out', 'in')),
    status        TEXT NOT NULL CHECK (status IN ('draft', 'sent', 'failed', 'received')),
    kind          TEXT NOT NULL DEFAULT 'email' CHECK (kind IN ('email', 'invite')),
    language      TEXT NOT NULL DEFAULT '',
    subject       TEXT NOT NULL DEFAULT '',
    body          TEXT NOT NULL DEFAULT '',
    body_en       TEXT NOT NULL DEFAULT '',
    body_zh       TEXT NOT NULL DEFAULT '',
    subject_en    TEXT NOT NULL DEFAULT '',
    subject_zh    TEXT NOT NULL DEFAULT '',
    to_email      TEXT NOT NULL DEFAULT '',   -- where it actually went (the test inbox in test mode)
    real_to_email TEXT NOT NULL DEFAULT '',   -- the contact's address
    from_email    TEXT NOT NULL DEFAULT '',
    reply_token   TEXT UNIQUE,                -- replies come back to reply+<token>@<inbound domain>
    provider_id   TEXT UNIQUE,                -- Resend's id (sent or received)
    in_reply_to   TEXT REFERENCES messages(id) ON DELETE SET NULL,
    classification JSONB NOT NULL DEFAULT '{}'::jsonb,
    lesson_ids    JSONB NOT NULL DEFAULT '[]'::jsonb,
    error         TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at       TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS messages_contact_idx ON messages(owner_id, contact_id, created_at);
CREATE INDEX IF NOT EXISTS messages_sent_idx ON messages(owner_id, direction, sent_at);

CREATE TABLE IF NOT EXISTS do_not_contact (
    owner_id   TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    email      TEXT NOT NULL,
    reason     TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (owner_id, email)
);
"""
