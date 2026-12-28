"""All SQL of API v1 (tables in sql/app.sql). Tests use tests/fake_store.py with the same methods."""
from datetime import datetime
from typing import Literal

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from app.api.settings import DAY_TIMEZONE, NEW_CHAT_TITLE
from app.api.schemas import Citation, Conversation, Message, Rating


class User(BaseModel):
    id: str
    email: str
    name: str | None
    surname: str | None
    avatar_url: str | None
    key_last4: str | None
    role: Literal["user", "admin"] = "user"
    blocked: bool = False


class Code(BaseModel):
    code_hash: str
    expires_at: datetime
    tries: int
    sent_at: datetime


USER_COLS = "u.id, u.email, u.name, u.surname, u.avatar_url, u.key_last4, u.role, u.blocked_at IS NOT NULL AS blocked"
MESSAGE_COLS = "id, role, created_at, status, text, sentences, citations, feedback"
# path without the act title in front: the UI shows the title on its own line
# A long пункт is stored in pieces (id#1, id#2) and cited by its own id: the pieces are joined in number order
CITATION_SQL = """
WITH c AS (
    SELECT split_part(id, '#', 1) AS id, lex_id, path, text, coalesce(nullif(split_part(id, '#', 2), ''), '0')::int AS piece
    FROM chunks WHERE split_part(id, '#', 1) = ANY(%s))
SELECT c.id, d.title AS act_title, string_agg(c.text, E'\n' ORDER BY c.piece) AS text,
       CASE WHEN starts_with(min(c.path), d.title || ' > ') THEN substr(min(c.path), length(d.title) + 4) ELSE min(c.path) END AS path,
       d.status AS act_status, d.entry_into_force, d.source_url
FROM c JOIN documents d USING (lex_id)
GROUP BY c.id, d.title, d.status, d.entry_into_force, d.source_url"""


class Store:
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

    # sign-in codes
    def get_code(self, email: str) -> Code | None:
        row = self._one("SELECT code_hash, expires_at, tries, sent_at FROM email_codes WHERE email = %s", (email,))
        return Code(**row) if row else None

    def save_code(self, email: str, code_hash: str, expires_at: datetime) -> None:
        self._run("""INSERT INTO email_codes (email, code_hash, expires_at) VALUES (%s, %s, %s)
            ON CONFLICT (email) DO UPDATE SET code_hash = EXCLUDED.code_hash, expires_at = EXCLUDED.expires_at,
            tries = 0, sent_at = now()""", (email, code_hash, expires_at))

    def add_try(self, email: str) -> None:
        self._run("UPDATE email_codes SET tries = tries + 1 WHERE email = %s", (email,))

    def delete_code(self, email: str) -> None:
        self._run("DELETE FROM email_codes WHERE email = %s", (email,))

    # users and sessions
    def user_by_email(self, email: str, new_id: str) -> User:
        self._run("INSERT INTO users (id, email) VALUES (%s, %s) ON CONFLICT (email) DO NOTHING", (new_id, email))
        return User(**self._one(f"SELECT {USER_COLS} FROM users u WHERE u.email = %s", (email,)))

    def add_session(self, token_hash: str, user_id: str, csrf_token: str, expires_at: datetime) -> None:
        self._run("INSERT INTO sessions (token_hash, user_id, csrf_token, expires_at) VALUES (%s, %s, %s, %s)",
                  (token_hash, user_id, csrf_token, expires_at))

    def session(self, token_hash: str) -> tuple[User, str, datetime] | None:
        """(user, CSRF token, expiry) of a live session."""
        row = self._one(f"""SELECT {USER_COLS}, s.csrf_token, s.expires_at FROM sessions s JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = %s AND s.expires_at > now() AND u.blocked_at IS NULL""", (token_hash,))
        return (User(**{k: row[k] for k in User.model_fields}), row["csrf_token"], row["expires_at"]) if row else None

    def extend_session(self, token_hash: str, expires_at: datetime) -> None:
        self._run("UPDATE sessions SET expires_at = %s WHERE token_hash = %s", (expires_at, token_hash))

    def delete_session(self, token_hash: str) -> None:
        self._run("DELETE FROM sessions WHERE token_hash = %s", (token_hash,))

    def set_profile(self, user_id: str, name: str, surname: str | None) -> None:
        self._run("UPDATE users SET name = %s, surname = %s WHERE id = %s", (name, surname, user_id))

    def set_avatar(self, user_id: str, url: str | None) -> None:
        self._run("UPDATE users SET avatar_url = %s WHERE id = %s", (url, user_id))

    def set_key(self, user_id: str, encrypted: bytes | None, last4: str | None) -> None:
        self._run("UPDATE users SET key_encrypted = %s, key_last4 = %s WHERE id = %s", (encrypted, last4, user_id))

    def key(self, user_id: str) -> bytes | None:
        row = self._one("SELECT key_encrypted FROM users WHERE id = %s", (user_id,))
        return row["key_encrypted"] if row else None

    def delete_user(self, user_id: str) -> None:
        """Sessions, chats and messages go with the user (ON DELETE CASCADE); checkpoints are the caller's job."""
        self._run("DELETE FROM users WHERE id = %s", (user_id,))

    # conversations and messages
    def conversations(self, user_id: str) -> list[Conversation]:
        rows = self._all("SELECT id, title, updated_at FROM conversations WHERE user_id = %s ORDER BY updated_at DESC",
                         (user_id,))
        return [Conversation(**r) for r in rows]

    def conversation(self, user_id: str, conversation_id: str) -> Conversation | None:
        row = self._one("SELECT id, title, updated_at FROM conversations WHERE id = %s AND user_id = %s",
                        (conversation_id, user_id))
        return Conversation(**row) if row else None

    def add_conversation(self, user_id: str, conversation_id: str, title: str) -> Conversation:
        row = self._one("INSERT INTO conversations (id, user_id, title) VALUES (%s, %s, %s) RETURNING id, title, updated_at",
                        (conversation_id, user_id, title))
        return Conversation(**row)

    def rename(self, user_id: str, conversation_id: str, title: str) -> Conversation | None:
        row = self._one("""UPDATE conversations SET title = %s WHERE id = %s AND user_id = %s
            RETURNING id, title, updated_at""", (title, conversation_id, user_id))
        return Conversation(**row) if row else None

    def delete_conversation(self, user_id: str, conversation_id: str) -> bool:
        return self._run("DELETE FROM conversations WHERE id = %s AND user_id = %s", (conversation_id, user_id)) > 0

    def messages(self, conversation_id: str) -> list[Message]:
        rows = self._all(f"SELECT {MESSAGE_COLS} FROM messages WHERE conversation_id = %s ORDER BY created_at, role DESC",
                         (conversation_id,))
        return [Message(**r) for r in rows]

    def add_exchange(self, conversation_id: str, question: Message, answer: Message, title: str,
                     cost_usd: float | None = None, trace: dict | None = None) -> Conversation:
        """Saves both messages and moves the chat to the top in one transaction.

        A chat still named NEW_CHAT_TITLE takes `title` (ponytail: a user who renames a chat to exactly that name
        gets it replaced on the next question)."""
        with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            for m in (question, answer):
                cur.execute(f"INSERT INTO messages (conversation_id, {MESSAGE_COLS}) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                            (conversation_id, m.id, m.role, m.created_at, m.status, m.text,
                             Jsonb([s.model_dump() for s in m.sentences]),
                             Jsonb([c.model_dump(mode="json") for c in m.citations]), m.feedback))
            cur.execute("UPDATE messages SET cost_usd = %s, trace = %s WHERE id = %s",
                        (cost_usd, Jsonb(trace) if trace else None, answer.id))
            row = cur.execute("""UPDATE conversations SET updated_at = %s,
                title = CASE WHEN title = %s THEN %s ELSE title END WHERE id = %s RETURNING id, title, updated_at""",
                              (answer.created_at, NEW_CHAT_TITLE, title, conversation_id)).fetchone()
        return Conversation(**row)

    def server_cost_today(self) -> float:
        """What the server key paid today (DAY_TIMEZONE); only server-key answers carry a cost."""
        return self._one("""SELECT coalesce(sum(cost_usd), 0)::float AS usd FROM messages
            WHERE created_at >= (date_trunc('day', now() AT TIME ZONE %s) AT TIME ZONE %s)""",
                         (DAY_TIMEZONE, DAY_TIMEZONE))["usd"]

    def set_feedback(self, user_id: str, message_id: str, rating: Rating, comment: str | None) -> bool:
        return self._run("""UPDATE messages m SET feedback = %s, feedback_comment = %s FROM conversations c
            WHERE m.id = %s AND m.role = 'assistant' AND c.id = m.conversation_id AND c.user_id = %s""",
                         (rating, comment, message_id, user_id)) > 0

    def citations(self, ids: list[str]) -> list[Citation]:
        """Cited пункты in the order of ids; ids not in the corpus are left out."""
        by_id = {r["id"]: Citation(**r) for r in self._all(CITATION_SQL, ([i.split("#")[0] for i in ids],))}
        return [by_id[i.split("#")[0]].model_copy(update={"id": i}) for i in ids if i.split("#")[0] in by_id]
