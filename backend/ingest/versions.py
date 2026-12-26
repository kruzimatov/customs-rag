"""Versions of an act's Markdown (table document_versions). Run once to import md_files/ as version 1:

  python -m ingest.versions md_files

Free (no API calls) and safe to rerun: an act that already has a version 1 is skipped.
"""
import argparse
import hashlib
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import psycopg
from pydantic import BaseModel

from app import config
from ingest.chunker import parse_header

INSERT = """
INSERT INTO document_versions (id, lex_id, version, markdown, sha256, status, source, created_by, created_at, published_at)
VALUES (%(id)s, %(lex_id)s, %(version)s, %(markdown)s, %(sha256)s, %(status)s, %(source)s, %(created_by)s,
        %(created_at)s, %(published_at)s)"""
IMPORT = INSERT + " ON CONFLICT (lex_id, version) DO NOTHING"


class Version(BaseModel):
    id: str
    lex_id: str
    version: int
    markdown: str
    sha256: str
    status: Literal["draft", "published", "superseded"]
    source: Literal["lex_url", "docx", "import"]
    created_by: str | None = None
    created_at: datetime
    published_at: datetime | None = None


def version_of(markdown: str, version: int, status: str, source: str, created_by: str | None = None) -> Version:
    now = datetime.now(UTC)
    return Version(id=str(uuid.uuid4()), lex_id=parse_header(markdown.splitlines())[0]["lex_id"], version=version,
                   markdown=markdown, sha256=hashlib.sha256(markdown.encode()).hexdigest(), status=status,
                   source=source, created_by=created_by, created_at=now,
                   published_at=now if status == "published" else None)


def import_folder(conn: psycopg.Connection, folder: Path) -> int:
    rows = [version_of(f.read_text(encoding="utf-8"), 1, "published", "import").model_dump()
            for f in sorted(folder.glob("*.md"))]
    with conn.cursor() as cur:
        cur.executemany(IMPORT, rows)
    conn.commit()
    return len(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    with psycopg.connect(config.DATABASE_URL) as conn:
        n = import_folder(conn, ap.parse_args().folder)
        total = conn.execute("SELECT count(*) FROM document_versions WHERE version = 1").fetchone()[0]
    print(f"read {n} files; {total} acts now have a version 1")
