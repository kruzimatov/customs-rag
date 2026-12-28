"""All SQL of the admin API (tables document_versions and jobs in sql/app.sql). Tests use tests/fake_admin_store.py."""
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.api.admin_schemas import (AuditRow, DocumentRow, FeedbackKind, FeedbackRow, Job, Overview, OverviewDay,
                                   QuestionDetail, QuestionKind, QuestionRow, UsageDay, UserRow, VersionInfo)
from app.api.settings import DAY_TIMEZONE, SLOW_SECONDS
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
       u.email AS user_email, a.citations, a.created_at
FROM messages a JOIN conversations c ON c.id = a.conversation_id LEFT JOIN users u ON u.id = c.user_id
LEFT JOIN LATERAL (
    SELECT text FROM messages m WHERE m.conversation_id = a.conversation_id AND m.role = 'user'
       AND m.created_at <= a.created_at ORDER BY m.created_at DESC LIMIT 1) q ON true
WHERE a.role = 'assistant' AND ({where})
ORDER BY a.created_at DESC LIMIT %s"""
FEEDBACK_WHERE = {"all": "a.feedback IS NOT NULL OR a.status = 'not_found'", "down": "a.feedback = 'down'",
                  "unanswered": "a.status = 'not_found'"}
# the question log: every answer with its question; the asker only as a pseudonym (md5 of the user id, not the email)
QUESTION_SQL = """
SELECT a.id AS message_id, q.text AS question, a.text AS answer, a.status, a.feedback, a.citations, a.trace, a.created_at,
       'U-' || left(md5(c.user_id), 6) AS user_ref
FROM messages a JOIN conversations c ON c.id = a.conversation_id
LEFT JOIN LATERAL (
    SELECT text FROM messages m WHERE m.conversation_id = a.conversation_id AND m.role = 'user'
       AND m.created_at <= a.created_at ORDER BY m.created_at DESC LIMIT 1) q ON true
WHERE a.role = 'assistant' AND ({where})
ORDER BY a.created_at DESC LIMIT %s"""
QUESTION_WHERE = {"all": "true", "slow": f"(a.trace->>'total_ms')::int > {SLOW_SECONDS * 1000}",
                  "not_found": "a.status = 'not_found'", "down": "a.feedback = 'down'"}
# answers in the period; "took" is question to answer
OVERVIEW_SQL = """
WITH a AS (
    SELECT m.status, m.feedback, m.cost_usd, c.user_id,
           m.created_at - (SELECT max(q.created_at) FROM messages q WHERE q.conversation_id = m.conversation_id
                           AND q.role = 'user' AND q.created_at <= m.created_at) AS took
    FROM messages m JOIN conversations c ON c.id = m.conversation_id
    WHERE m.role = 'assistant' AND m.created_at > now() - make_interval(days => %(days)s))
SELECT count(*) AS questions, count(*) FILTER (WHERE status = 'answered') AS answered,
       count(*) FILTER (WHERE status = 'not_found') AS not_found,
       count(*) FILTER (WHERE status = 'clarification_needed') AS clarification,
       count(*) FILTER (WHERE feedback = 'up') AS feedback_up, count(*) FILTER (WHERE feedback = 'down') AS feedback_down,
       count(DISTINCT user_id) AS active_users,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM took)) AS median_seconds,
       coalesce(sum(cost_usd), 0)::float AS cost_usd,
       (SELECT count(*) FROM users WHERE created_at > now() - make_interval(days => %(days)s)) AS new_users,
       (SELECT count(*) FROM users) AS total_users, (SELECT count(*) FROM documents) AS documents,
       (SELECT count(*) FROM documents WHERE NOT searchable) AS hidden_documents
FROM a"""
PER_DAY_SQL = """
SELECT d::date AS day, count(m.id) FILTER (WHERE m.status = 'answered') AS answered,
       count(m.id) FILTER (WHERE m.status = 'not_found') AS not_found,
       count(m.id) FILTER (WHERE m.status = 'clarification_needed') AS clarification
FROM generate_series((now() AT TIME ZONE %(tz)s)::date - (%(days)s - 1), (now() AT TIME ZONE %(tz)s)::date,
                     interval '1 day') d
LEFT JOIN messages m ON m.role = 'assistant' AND (m.created_at AT TIME ZONE %(tz)s)::date = d::date
GROUP BY 1 ORDER BY 1"""
USER_SQL = """
SELECT u.id, u.email, u.name, u.surname, u.role, u.blocked_at IS NOT NULL AS blocked, u.created_at,
       coalesce(s.questions, 0) AS questions, s.last_active
FROM users u LEFT JOIN (
    SELECT c.user_id, count(*) AS questions, max(m.created_at) AS last_active
    FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.role = 'user' GROUP BY c.user_id
) s ON s.user_id = u.id"""
AUDIT_SQL = """
SELECT l.id, u.email AS actor, l.action, l.target, l.detail, l.created_at
FROM audit_log l LEFT JOIN users u ON u.id = l.actor_id ORDER BY l.created_at DESC LIMIT %s"""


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

    def feedback(self, kind: FeedbackKind = "all", limit: int = 100) -> list[FeedbackRow]:
        return [FeedbackRow(**r) for r in self._all(FEEDBACK_SQL.format(where=FEEDBACK_WHERE[kind]), (limit,))]

    def overview(self, days: int) -> Overview:
        params = {"days": days, "tz": DAY_TIMEZONE}
        per_day = [OverviewDay(**r) for r in self._all(PER_DAY_SQL, params)]
        return Overview(**self._one(OVERVIEW_SQL, params), days=days, per_day=per_day,
                        unanswered=self.feedback("unanswered", 5))

    # users and the audit log
    def users(self) -> list[UserRow]:
        return [UserRow(**r) for r in self._all(USER_SQL + " ORDER BY s.last_active DESC NULLS LAST, u.created_at DESC")]

    def user(self, user_id: str) -> UserRow | None:
        row = self._one(USER_SQL + " WHERE u.id = %s", (user_id,))
        return UserRow(**row) if row else None

    def set_role(self, user_id: str, role: str) -> None:
        self._run("UPDATE users SET role = %s WHERE id = %s", (role, user_id))

    def set_blocked(self, user_id: str, blocked: bool) -> None:
        """Blocking also ends every session of the user at once."""
        with self.pool.connection() as conn:
            conn.execute("UPDATE users SET blocked_at = CASE WHEN %s THEN now() END WHERE id = %s", (blocked, user_id))
            if blocked:
                conn.execute("DELETE FROM sessions WHERE user_id = %s", (user_id,))

    def add_audit(self, actor_id: str | None, action: str, target: str, detail: str | None = None) -> None:
        self._run("INSERT INTO audit_log (actor_id, action, target, detail) VALUES (%s, %s, %s, %s)",
                  (actor_id, action, target, detail))

    def audit(self, limit: int = 200) -> list[AuditRow]:
        return [AuditRow(**r) for r in self._all(AUDIT_SQL, (limit,))]

    def questions(self, kind: QuestionKind = "all", limit: int = 200) -> list[QuestionRow]:
        return [_question_row(r) for r in self._all(QUESTION_SQL.format(where=QUESTION_WHERE[kind]), (limit,))]

    def question(self, message_id: str) -> QuestionDetail | None:
        rows = self._all(QUESTION_SQL.format(where="a.id = %s"), (message_id, 1))
        if not rows:
            return None
        r, t = rows[0], rows[0]["trace"] or {}
        return QuestionDetail(**_question_row(r).model_dump(), answer=r["answer"], citations=r["citations"],
                              steps=t.get("steps", []), models=t.get("models", {}), search_question=t.get("search_question"),
                              candidates=t.get("candidates", 0), shown=t.get("shown", []), selected=t.get("selected", []),
                              attempts=t.get("attempts", 0))

    def asker_email(self, message_id: str) -> str | None:
        rows = self._all("""SELECT u.email FROM messages a JOIN conversations c ON c.id = a.conversation_id
            JOIN users u ON u.id = c.user_id WHERE a.id = %s AND a.role = 'assistant'""", (message_id,))
        return rows[0]["email"] if rows else None


def _question_row(r: dict) -> QuestionRow:
    t = r["trace"] or {}
    return QuestionRow(message_id=r["message_id"], question=r["question"], status=r["status"], feedback=r["feedback"],
                       user_ref=r["user_ref"], total_ms=t.get("total_ms"), answer_model=t.get("models", {}).get("answer"),
                       created_at=r["created_at"])
