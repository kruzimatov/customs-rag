CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    lex_id           text PRIMARY KEY,
    title            text NOT NULL,
    form             text,
    status           text NOT NULL DEFAULT 'unknown',  -- in_force | repealed | unknown
    entry_into_force date,
    adopted_by       text,
    source_url       text,
    file             text NOT NULL
);

CREATE TABLE IF NOT EXISTS chunks (
    id        text PRIMARY KEY,                -- citation ID, e.g. lex-4587239/pril-1/p-3
    lex_id    text NOT NULL REFERENCES documents(lex_id) ON DELETE CASCADE,
    path      text NOT NULL,                   -- header: title > глава > статья > п.
    text      text NOT NULL,
    inferred  boolean NOT NULL DEFAULT false,  -- пункт number guessed by parser
    embedding vector(1536),                    -- text-embedding-3-small
    tsv       tsvector GENERATED ALWAYS AS (to_tsvector('russian', path || ' ' || text)) STORED
);

CREATE INDEX IF NOT EXISTS chunks_lex_id_idx    ON chunks (lex_id);
CREATE INDEX IF NOT EXISTS chunks_tsv_idx       ON chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops);
