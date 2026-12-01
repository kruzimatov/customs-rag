"""Sync chunks into Postgres, then embed the chunks that have no vector yet.

Run: python -m ingest.load md_files [--lex 4587239 ...] [--yes]
Safe to rerun: unchanged chunks keep their embedding and are never paid for twice.
With EMBED_PROVIDER=local the vectors come from the local model: free, no confirmation.
"""
import argparse
from pathlib import Path

import numpy as np
import psycopg
from psycopg import sql
import tiktoken
from langchain_openai import OpenAIEmbeddings
from pgvector.psycopg import register_vector

from app import config
from app.rag import embed_gemini, embed_local
from ingest.chunker import chunk_file, embed_text

BATCH = 100

UPSERT_DOC = """
INSERT INTO documents (lex_id, title, form, status, searchable, entry_into_force, adopted_by, source_url, file)
VALUES (%(lex_id)s, %(title)s, %(form)s, %(status)s, %(searchable)s, %(entry_into_force)s, %(adopted_by)s, %(source_url)s, %(file)s)
ON CONFLICT (lex_id) DO UPDATE SET
    title = EXCLUDED.title, form = EXCLUDED.form,
    -- A legacy source file can omit legal metadata. Do not turn a status
    -- verified in an earlier ingest into unknown merely by reloading it.
    status = CASE WHEN EXCLUDED.status = 'unknown' THEN documents.status ELSE EXCLUDED.status END,
    -- A scoped-out document must be re-enabled deliberately, not by a routine
    -- source re-ingest that happens to omit its research-only marker.
    searchable = documents.searchable AND EXCLUDED.searchable,
    entry_into_force = COALESCE(EXCLUDED.entry_into_force, documents.entry_into_force),
    adopted_by = COALESCE(EXCLUDED.adopted_by, documents.adopted_by),
    source_url = EXCLUDED.source_url, file = EXCLUDED.file
"""

UPSERT_CHUNK = sql.SQL("""
INSERT INTO chunks (id, lex_id, path, text, inferred)
VALUES (%(id)s, %(lex_id)s, %(path)s, %(text)s, %(inferred)s)
ON CONFLICT (id) DO UPDATE SET
    lex_id = EXCLUDED.lex_id, path = EXCLUDED.path, text = EXCLUDED.text, inferred = EXCLUDED.inferred,
    {col} = CASE WHEN chunks.path = EXCLUDED.path AND chunks.text = EXCLUDED.text THEN chunks.{col} END
""").format(col=sql.Identifier(config.EMBED_COLUMN))
# ponytail: only EMBED_COLUMN is reset when a chunk changes; other vector columns keep vectors of the old text


def sync(conn, files):
    """Write documents and chunks; drop chunks that no longer exist in a file."""
    lex_ids = []
    for f in files:
        doc, chunks = chunk_file(f)
        lex_ids.append(doc["lex_id"])
        conn.execute(UPSERT_DOC, {"searchable": True, **doc})  # the 25 Nov chunker has no searchable field
        conn.execute(
            "DELETE FROM chunks WHERE lex_id = %s AND NOT id = ANY(%s)", (doc["lex_id"], [c["id"] for c in chunks])
        )
        with conn.cursor() as cur:
            cur.executemany(UPSERT_CHUNK, chunks)
    conn.commit()
    # documents whose file was removed stay in the DB; delete them by lex_id
    return lex_ids


def embed_missing(conn, lex_ids, yes):
    col = sql.Identifier(config.EMBED_COLUMN)
    rows = conn.execute(
        sql.SQL("SELECT id, path, text FROM chunks WHERE {} IS NULL AND lex_id = ANY(%s) ORDER BY id").format(col),
        (lex_ids,),
    ).fetchall()
    texts = [embed_text({"path": path, "text": text}) for _, path, text in rows]
    if config.EMBED_PROVIDER == "local":
        print(f"{len(rows)} chunks to embed locally ({config.EMBED_MODEL} into {config.EMBED_COLUMN})")
        _save(conn, col, rows, texts, embed_local.encode)
        return
    if config.EMBED_PROVIDER == "gemini":
        piece_count = sum(len(embed_gemini.pieces(text)) for text in texts)
        print(f"{len(rows)} chunks to embed with Gemini ({config.EMBED_MODEL} into {config.EMBED_COLUMN}); "
              f"{piece_count - len(rows)} additional long-text pieces")
        if not rows or (not yes and input("Embed now? This is a paid Google API call. [y/N] ").strip().lower() != "y"):
            return
        _save(conn, col, rows, texts, embed_gemini.documents)
        return
    enc = tiktoken.encoding_for_model(config.EMBED_MODEL)
    print(f"{len(rows)} chunks to embed, {sum(len(enc.encode(t)) for t in texts)} tokens "
          f"({config.EMBED_MODEL} into {config.EMBED_COLUMN})")
    if not rows or (not yes and input("Embed now? This is a paid API call. [y/N] ").strip().lower() != "y"):
        return
    model = OpenAIEmbeddings(model=config.EMBED_MODEL, dimensions=config.EMBED_DIMENSIONS)
    _save(conn, col, rows, texts, model.embed_documents)


def _save(conn, col, rows, texts, embed):
    for i in range(0, len(rows), BATCH):
        vectors = embed(texts[i : i + BATCH])
        with conn.cursor() as cur:
            cur.executemany(
                sql.SQL("UPDATE chunks SET {} = %s WHERE id = %s").format(col),
                [(np.array(v), r[0]) for v, r in zip(vectors, rows[i : i + BATCH], strict=True)],
            )
        conn.commit()  # each batch is saved, so a crash loses at most one batch
        print(f"embedded {min(i + BATCH, len(rows))}/{len(rows)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--lex", nargs="*", help="only these Lex IDs")
    ap.add_argument("--yes", action="store_true", help="skip the cost confirmation")
    a = ap.parse_args()
    files = sorted(Path(a.folder).glob("*.md"))
    if a.lex:
        files = [f for f in files if any(f"**Lex ID:** {x}\n" in f.read_text(encoding="utf-8")[:500] for x in a.lex)]
    with psycopg.connect(config.DATABASE_URL) as conn:
        register_vector(conn)
        lex_ids = sync(conn, files)
        print(f"synced {len(files)} files")
        embed_missing(conn, lex_ids, a.yes)


if __name__ == "__main__":
    main()
