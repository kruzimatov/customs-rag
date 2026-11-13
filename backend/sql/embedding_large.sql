-- Second vector column for comparing embedding models; the app reads the column named by EMBED_COLUMN.
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS embedding_large vector(1536);  -- text-embedding-3-large, dimensions=1536
CREATE INDEX IF NOT EXISTS chunks_embedding_large_idx ON chunks USING hnsw (embedding_large vector_cosine_ops);
