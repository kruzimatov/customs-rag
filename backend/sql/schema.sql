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

-- added later: one column per embedding model, chosen by EMBED_COLUMN
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS embedding_large vector(1536);  -- text-embedding-3-large at 1536 dims
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS embedding_bge vector(1024);    -- BAAI/bge-m3, local
CREATE INDEX IF NOT EXISTS chunks_embedding_large_idx ON chunks USING hnsw (embedding_large vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_embedding_bge_idx ON chunks USING hnsw (embedding_bge vector_cosine_ops);
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS embedding_large_v2 vector(1536);  -- text-embedding-3-large on the 15 Nov chunk paths
CREATE INDEX IF NOT EXISTS chunks_embedding_large_v2_idx ON chunks USING hnsw (embedding_large_v2 vector_cosine_ops);
