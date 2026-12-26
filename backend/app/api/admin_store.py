"""All SQL of the admin API (tables document_versions and jobs in sql/app.sql). Tests use tests/fake_admin_store.py."""
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.api.admin_schemas import DocumentRow, FeedbackRow, Job, UsageDay, VersionInfo
from app.api.settings import DAY_TIMEZONE
from ingest.chunker import chunk_text
from ingest.load import embed_in_transaction, sync_doc
from ingest.versions import INSERT as INSERT_VERSION, Version

DOCUMENT_SQL = """
SELECT d.lex_id, d.title, d.status, d.searchable,
       (SELECT count(*) FROM chunks c WHERE c.lex_id = d.lex_id) AS chunk_count,
       v.version, v.published_at AS updated_at
FROM documents d LEFT JOIN document_versions v ON v.lex_id = d.lex_id AND v.status = 'published'"""
VERSION_SQL = """
SELECT v.id, v.lex_id, v.version, v.status, v.source, u.email AS created_by, v.created_at, v.published_at
FROM document_versions v LEFT JOIN users u ON u.id = v.created_by"""
JOB_SQL = """
SELECT j.id, j.kind, j.version_id, v.lex_id, j.state, j.progress, j.error, u.email AS created_by,
       j.created_at, j.started_at, j.finished_at
FROM jobs j LEFT JOIN document_versions v ON v.id = j.version_id LEFT JOIN users u ON u.id = j.created_by"""
# the question of an answer is the newest user message before it in the same chat
FEEDBACK_SQL = """
SELECT a.id AS message_id, q.text AS question, a.text AS answer, a.status, a.feedback, a.feedback_comment AS comment,
       a.created_at
FROM messages a LEFT JOIN LATERAL (
    SELECT text FROM messages m WHERE m.conversation_id = a.conversation_id AND m.role = 'user'
       AND m.created_at <= a.created_at ORDER BY m.created_at DESC LIMIT 1) q ON true
WHERE a.role = 'assistant' AND (a.feedback = 'down' OR a.status = 'not_found')
ORDER BY a.created_at DESC LIMIT %s"""


class AdminStore:
    def __init__(self, pool: ConnectionPool):
        self.pool = pool

    def _all(self, query: str, params: tuple = ()) -> list[dict]:
        with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            return cur.execute(query, params).fetchall()

    def _one(self, query: str, params: tuple = ()) -> dict | None:
        rows = self._all(query, params)
        return rows[0] if rows else None

    def _run(self, query: str, params: tuple = ()) -> int:
        with self.pool.connection() as conn:
            return conn.execute(query, params).rowcount

    # documents and versions
    def documents(self) -> list[DocumentRow]:
        return [DocumentRow(**r) for r in self._all(DOCUMENT_SQL + " ORDER BY d.title")]

    def document(self, lex_id: str) -> DocumentRow | None:
        row = self._one(DOCUMENT_SQL + " WHERE d.lex_id = %s", (lex_id,))
        return DocumentRow(**row) if row else None

    def versions(self, lex_id: str) -> list[VersionInfo]:
        return [VersionInfo(**r) for r in self._all(VERSION_SQL + " WHERE v.lex_id = %s ORDER BY v.version DESC", (lex_id,))]

    def version(self, version_id: str) -> Version | None:
        row = self._one("SELECT * FROM document_versions WHERE id = %s", (version_id,))
        return Version(**row) if row else None

    def version_info(self, version_id: str) -> VersionInfo | None:
        row = self._one(VERSION_SQL + " WHERE v.id = %s", (version_id,))
        return VersionInfo(**row) if row else None

    def next_version(self, lex_id: str) -> int:
        return self._one("SELECT coalesce(max(version), 0) + 1 AS n FROM document_versions WHERE lex_id = %s", (lex_id,))["n"]

    def add_version(self, v: Version) -> None:
        self._run(INSERT_VERSION, v.model_dump())

    def live_chunks(self, lex_id: str) -> dict[str, tuple[str, str]]:
        """{пункт id: (path, text)} of the act as the chatbot sees it now."""
        return {r["id"]: (r["path"], r["text"]) for r in self._all("SELECT id, path, text FROM chunks WHERE lex_id = %s", (lex_id,))}

    def file_name(self, lex_id: str) -> str:
        row = self._one("SELECT file FROM documents WHERE lex_id = %s", (lex_id,))
        return row["file"] if row else f"lex-{lex_id}.md"

    def same_title(self, title: str, lex_id: str) -> list[str]:
        """Other acts with this title: the same act stored under its Uzbek or Russian lex.uz ID."""
        return [r["lex_id"] for r in self._all("SELECT lex_id FROM documents WHERE lower(title) = lower(%s) AND lex_id <> %s",
                                               (title, lex_id))]

    def set_searchable(self, lex_id: str, searchable: bool) -> bool:
        return self._run("UPDATE documents SET searchable = %s WHERE lex_id = %s", (searchable, lex_id)) > 0

    def publish(self, version_id: str) -> int:
        """Make a version the live text of its act in one transaction: chunks, their vectors and the version
        statuses commit together, so a failed embedding call changes nothing. Returns the пункты embedded."""
        with self.pool.connection() as conn:  # commits on success, rolls back on any exception
            row = conn.execute("SELECT lex_id, markdown FROM document_versions WHERE id = %s FOR UPDATE",
                               (version_id,)).fetchone()
            lex_id, markdown = row
            conn.execute("SELECT 1 FROM document_versions WHERE lex_id = %s FOR UPDATE", (lex_id,))  # one publish per act
            doc, chunks = chunk_text(markdown, self.file_name(lex_id))
            sync_doc(conn, doc, chunks)
            embedded = embed_in_transaction(conn, [lex_id])
            conn.execute("UPDATE document_versions SET status = 'superseded' WHERE lex_id = %s AND status = 'published'",
                         (lex_id,))
            conn.execute("UPDATE document_versions SET status = 'published', published_at = now() WHERE id = %s",
                         (version_id,))
        return embedded

    # jobs
    def jobs(self, limit: int = 50) -> list[Job]:
        return [Job(**r) for r in self._all(JOB_SQL + " ORDER BY j.created_at DESC LIMIT %s", (limit,))]

    def job(self, job_id: str) -> Job | None:
        row = self._one(JOB_SQL + " WHERE j.id = %s", (job_id,))
        return Job(**row) if row else None

    def add_job(self, job_id: str, kind: str, version_id: str | None, user_id: str) -> None:
        self._run("INSERT INTO jobs (id, kind, version_id, created_by) VALUES (%s, %s, %s, %s)",
                  (job_id, kind, version_id, user_id))

    def set_job(self, job_id: str, state: str, progress: int, error: str | None = None) -> None:
        self._run("""UPDATE jobs SET state = %s, progress = %s, error = %s,
            started_at = CASE WHEN %s = 'running' THEN now() ELSE started_at END,
            finished_at = CASE WHEN %s IN ('done', 'failed') THEN now() END WHERE id = %s""",
                  (state, progress, error, state, state, job_id))

    def fail_unfinished_jobs(self) -> int:
        """At startup: a job that was queued or running when the process stopped will never finish."""
        return self._run("""UPDATE jobs SET state = 'failed', error = 'stopped by a server restart', finished_at = now()
            WHERE state IN ('queued', 'running')""")

    # usage and feedback
    def usage(self, days: int) -> list[UsageDay]:
        rows = self._all("""SELECT (created_at AT TIME ZONE %s)::date AS day, count(*) AS questions,
            coalesce(sum(cost_usd), 0)::float AS cost_usd FROM messages
            WHERE role = 'assistant' AND created_at > now() - make_interval(days => %s) GROUP BY 1 ORDER BY 1 DESC""",
                         (DAY_TIMEZONE, days))
        return [UsageDay(**r) for r in rows]

    def feedback(self, limit: int = 100) -> list[FeedbackRow]:
        return [FeedbackRow(**r) for r in self._all(FEEDBACK_SQL, (limit,))]
