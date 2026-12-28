-- Accounts and saved chats for the web app (API v1). Idempotent: the API runs it at startup.

CREATE TABLE IF NOT EXISTS users (
    id            text PRIMARY KEY,
    email         text NOT NULL UNIQUE,                -- stored lower-case
    name          text,                                -- required in the UI before the first question
    surname       text,
    avatar_url    text,
    key_encrypted bytea,                               -- the user's OpenRouter key, encrypted (BE-04)
    key_last4     text,
    created_at    timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE users ADD COLUMN IF NOT EXISTS surname text;  -- added 4 Dec, after the first local tables

CREATE TABLE IF NOT EXISTS sessions (
    token_hash text PRIMARY KEY,                       -- sha256 of the cookie value; the value itself is never stored
    user_id    text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token text NOT NULL,
    expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_user_idx ON sessions (user_id);

CREATE TABLE IF NOT EXISTS email_codes (
    email      text PRIMARY KEY,
    code_hash  text NOT NULL,                          -- HMAC of email and code; the code itself is never stored
    expires_at timestamptz NOT NULL,
    tries      int NOT NULL DEFAULT 0,
    sent_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS conversations (
    id         text PRIMARY KEY,                       -- also the LangGraph thread_id holding the chat memory
    user_id    text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title      text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS conversations_user_idx ON conversations (user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS messages (
    id               text PRIMARY KEY,
    conversation_id  text NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role             text NOT NULL CHECK (role IN ('user', 'assistant')),
    status           text CHECK (status IN ('answered', 'not_found', 'clarification_needed')),
    text             text NOT NULL,
    sentences        jsonb NOT NULL DEFAULT '[]',
    citations        jsonb NOT NULL DEFAULT '[]',     -- snapshot of the cited пункты as shown with the answer
    feedback         text CHECK (feedback IN ('up', 'down')),
    feedback_comment text,
    created_at       timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS messages_conversation_idx ON messages (conversation_id, created_at);

-- Admin panel (26 Dec): every text of an act ever drafted or published; at most one published per act
CREATE TABLE IF NOT EXISTS document_versions (
    id           text PRIMARY KEY,
    lex_id       text NOT NULL,                       -- no FK: a draft of a new act has no documents row yet
    version      int NOT NULL,
    markdown     text NOT NULL,
    sha256       text NOT NULL,
    status       text NOT NULL CHECK (status IN ('draft', 'published', 'superseded')),
    source       text NOT NULL CHECK (source IN ('lex_url', 'docx', 'import')),
    created_by   text REFERENCES users(id) ON DELETE SET NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz,
    UNIQUE (lex_id, version)
);
CREATE UNIQUE INDEX IF NOT EXISTS document_versions_published_idx ON document_versions (lex_id) WHERE status = 'published';

CREATE TABLE IF NOT EXISTS jobs (
    id          text PRIMARY KEY,
    kind        text NOT NULL CHECK (kind IN ('fetch', 'publish')),
    version_id  text REFERENCES document_versions(id) ON DELETE CASCADE,
    state       text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued', 'running', 'done', 'failed')),
    progress    int NOT NULL DEFAULT 0,               -- percent
    error       text,
    created_by  text REFERENCES users(id) ON DELETE SET NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    started_at  timestamptz,
    finished_at timestamptz
);
CREATE INDEX IF NOT EXISTS jobs_created_idx ON jobs (created_at DESC);

ALTER TABLE users ADD COLUMN IF NOT EXISTS role text NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin'));
ALTER TABLE messages ADD COLUMN IF NOT EXISTS cost_usd numeric;  -- what the answer cost; feeds the daily limit

-- admin console: blocked users lose their sessions and cannot sign in; every admin change is logged
ALTER TABLE users ADD COLUMN IF NOT EXISTS blocked_at timestamptz;

CREATE TABLE IF NOT EXISTS audit_log (
    id         bigserial PRIMARY KEY,
    actor_id   text REFERENCES users(id) ON DELETE SET NULL,
    action     text NOT NULL CHECK (action IN ('draft_added', 'published', 'publish_failed', 'hidden', 'shown',
                                               'role_changed', 'blocked', 'unblocked', 'user_revealed')),
    target     text NOT NULL,                         -- lex_id of an act or email of a user
    detail     text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS audit_log_created ON audit_log (created_at DESC);

-- question log (28 Dec): per answer, the time of each step, the models and what search found; admins see it without
-- the asker's email, and showing the email is written to audit_log
ALTER TABLE messages ADD COLUMN IF NOT EXISTS trace jsonb;
ALTER TABLE audit_log DROP CONSTRAINT IF EXISTS audit_log_action_check;
ALTER TABLE audit_log ADD CONSTRAINT audit_log_action_check CHECK (action IN ('draft_added', 'published', 'publish_failed',
    'hidden', 'shown', 'role_changed', 'blocked', 'unblocked', 'user_revealed'));
