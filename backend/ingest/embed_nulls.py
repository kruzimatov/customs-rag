"""Embed every chunk that has no vector in EMBED_COLUMN. Paid: run only after the cost is approved.

  python -m ingest.embed_nulls
"""
import psycopg
from pgvector.psycopg import register_vector

from app import config
from ingest.load import embed_missing

if __name__ == "__main__":
    with psycopg.connect(config.DATABASE_URL) as conn:
        register_vector(conn)
        embed_missing(conn, [r[0] for r in conn.execute("SELECT lex_id FROM documents")], True)
