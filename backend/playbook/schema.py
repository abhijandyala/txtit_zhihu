"""Playbook tables: every dot in the web is a node, every line is a link.

Node kinds:
  you                        - the owner's own company: the hub, linked to every country it sells to
  country, company, contact  - who we talk to
  interaction                - one call or email, with its mood and summary
  lesson                     - a rule ("fix next time") or a win ("keep doing"),
                               filed under a scope: person, company, country or everyone
"""

EMBED_DIM = 1536  # text-embedding-3-small

NODE_KINDS = ("you", "country", "company", "contact", "interaction", "lesson")
LESSON_SCOPES = ("person", "company", "country", "everyone")
LESSON_TYPES = ("rule", "win")
LINK_KINDS = ("works_at", "in_country", "about", "taught", "confirms", "contradicts", "applies_to", "sells_to", "used_in")

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS nodes (
    id          TEXT PRIMARY KEY,
    owner_id    TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    kind        TEXT NOT NULL CHECK (kind IN ({", ".join(f"'{k}'" for k in NODE_KINDS)})),
    title       TEXT NOT NULL,
    body        TEXT NOT NULL DEFAULT '',
    data        JSONB NOT NULL DEFAULT '{{}}'::jsonb,
    mood        TEXT,
    strength    INTEGER NOT NULL DEFAULT 1 CHECK (strength >= 0),
    scope       TEXT CHECK (scope IS NULL OR scope IN ({", ".join(f"'{s}'" for s in LESSON_SCOPES)})),
    lesson_type TEXT CHECK (lesson_type IS NULL OR lesson_type IN ({", ".join(f"'{t}'" for t in LESSON_TYPES)})),
    embedding   vector({EMBED_DIM}),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS nodes_owner_kind_idx ON nodes(owner_id, kind);
CREATE INDEX IF NOT EXISTS nodes_owner_title_idx ON nodes(owner_id, kind, lower(title));
CREATE INDEX IF NOT EXISTS nodes_embedding_idx ON nodes USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS links (
    id         BIGSERIAL PRIMARY KEY,
    owner_id   TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    src        TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    dst        TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    kind       TEXT NOT NULL CHECK (kind IN ({", ".join(f"'{k}'" for k in LINK_KINDS)})),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (src, dst, kind)
);
CREATE INDEX IF NOT EXISTS links_owner_idx ON links(owner_id);
CREATE INDEX IF NOT EXISTS links_src_idx ON links(src);
CREATE INDEX IF NOT EXISTS links_dst_idx ON links(dst);
-- Phase 5: the "you" hub and "sells_to" links (existing tables keep their old CHECKs otherwise)
ALTER TABLE nodes DROP CONSTRAINT IF EXISTS nodes_kind_check;
ALTER TABLE nodes ADD CONSTRAINT nodes_kind_check CHECK (kind IN ({", ".join(f"'{k}'" for k in NODE_KINDS)}));
ALTER TABLE links DROP CONSTRAINT IF EXISTS links_kind_check;
ALTER TABLE links ADD CONSTRAINT links_kind_check CHECK (kind IN ({", ".join(f"'{k}'" for k in LINK_KINDS)}));
"""
