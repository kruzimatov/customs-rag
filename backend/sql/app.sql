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
