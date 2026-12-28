"""In-memory stand-in for app.api.admin_store.AdminStore with the same methods, so admin route tests need no database."""
from datetime import UTC, datetime

import hashlib

from app.api.admin_schemas import AuditRow, DocumentRow, Job, Overview, QuestionDetail, QuestionRow, UserRow, VersionInfo
from ingest.chunker import chunk_text


class FakeAdminStore:
    def __init__(self, live: dict[str, dict[str, tuple[str, str]]] | None = None, people=None):
        self.live = live or {}  # lex_id -> {пункт id: (path, text)}
        self.people = people  # the FakeStore holding users and sessions
        self.log: list[AuditRow] = []
        self.versions_: dict[str, object] = {}
        self.jobs_: dict[str, Job] = {}
        self.hidden: set[str] = set()
        self.publish_error: Exception | None = None

    def _row(self, lex_id):
        published = [v for v in self.versions_.values() if v.lex_id == lex_id and v.status == "published"]
        return DocumentRow(lex_id=lex_id, title=f"Act {lex_id}", status="in_force", searchable=lex_id not in self.hidden,
                           chunk_count=len(self.live[lex_id]), version=published[0].version if published else None,
                           updated_at=published[0].published_at if published else None)

    def documents(self):
        return [self._row(x) for x in self.live]

    def document(self, lex_id):
        return self._row(lex_id) if lex_id in self.live else None

    def versions(self, lex_id):
        return sorted((self.version_info(v.id) for v in self.versions_.values() if v.lex_id == lex_id),
                      key=lambda v: -v.version)

    def version(self, version_id):
        return self.versions_.get(version_id)

    def version_info(self, version_id):
        v = self.versions_.get(version_id)
        return VersionInfo(**v.model_dump(exclude={"markdown", "sha256", "created_by"}), created_by=None) if v else None

    def next_version(self, lex_id):
        return 1 + max((v.version for v in self.versions_.values() if v.lex_id == lex_id), default=0)

    def add_version(self, v):
        self.versions_[v.id] = v

    def live_chunks(self, lex_id):
        return dict(self.live.get(lex_id, {}))

    def same_title(self, title, lex_id):
        return []

    def set_searchable(self, lex_id, searchable):
        if lex_id not in self.live:
            return False
        (self.hidden.discard if searchable else self.hidden.add)(lex_id)
        return True

    def publish(self, version_id):
        if self.publish_error:
            raise self.publish_error
        v = self.versions_[version_id]
        _, chunks = chunk_text(v.markdown, "x.md")
        before = self.live.get(v.lex_id, {})
        self.live[v.lex_id] = {c["id"]: (c["path"], c["text"]) for c in chunks}
        for other in self.versions_.values():
            if other.lex_id == v.lex_id and other.status == "published":
                other.status = "superseded"
        v.status, v.published_at = "published", datetime.now(UTC)
        return sum(before.get(i) != pt for i, pt in self.live[v.lex_id].items())

    def jobs(self, limit=50):
        return list(self.jobs_.values())[-limit:]

    def job(self, job_id):
        return self.jobs_.get(job_id)

    def add_job(self, job_id, kind, version_id, user_id):
        lex_id = self.versions_[version_id].lex_id if version_id else None
        self.jobs_[job_id] = Job(id=job_id, kind=kind, version_id=version_id, lex_id=lex_id, state="queued", progress=0,
                                 error=None, created_by=None, created_at=datetime.now(UTC), started_at=None, finished_at=None)

    def set_job(self, job_id, state, progress, error=None):
        self.jobs_[job_id] = self.jobs_[job_id].model_copy(update={"state": state, "progress": progress, "error": error})

    def usage(self, days):
        return []

    def feedback(self, kind="all", limit=100):
        return []

    def overview(self, days):
        return Overview(days=days, questions=0, answered=0, not_found=0, clarification=0, feedback_up=0, feedback_down=0,
                        active_users=0, new_users=len(self.people.users), total_users=len(self.people.users),
                        median_seconds=None, cost_usd=0, documents=len(self.live), hidden_documents=len(self.hidden),
                        per_day=[], unanswered=[])

    def user(self, user_id):
        u = self.people.users.get(user_id)
        return UserRow(**u.model_dump(include={"id", "email", "name", "surname", "role", "blocked"}), questions=0,
                       last_active=None, created_at=datetime.now(UTC)) if u else None

    def users(self):
        return [self.user(i) for i in self.people.users]

    def set_role(self, user_id, role):
        self.people.users[user_id] = self.people.users[user_id].model_copy(update={"role": role})

    def set_blocked(self, user_id, blocked):
        self.people.users[user_id] = self.people.users[user_id].model_copy(update={"blocked": blocked})
        if blocked:
            for token in [t for t, (uid, _, _) in self.people.sessions.items() if uid == user_id]:
                self.people.sessions.pop(token)

    def add_audit(self, actor_id, action, target, detail=None):
        actor = self.people.users[actor_id].email if self.people and actor_id in self.people.users else None
        self.log.insert(0, AuditRow(id=len(self.log) + 1, actor=actor, action=action, target=target, detail=detail,
                                    created_at=datetime.now(UTC)))

    def audit(self, limit=200):
        return self.log[:limit]

    def _answers(self):  # (user id, question, answer) over every chat, newest first
        out = []
        for cid, msgs in self.people.msgs.items():
            uid = self.people.chats[cid][0]
            out += [(uid, q, a) for q, a in zip(msgs[::2], msgs[1::2])]
        return sorted(out, key=lambda x: x[2].created_at, reverse=True)

    def _question(self, uid, q, a):
        t = self.people.traces.get(a.id) or {}
        return QuestionRow(message_id=a.id, question=q.text, status=a.status, feedback=a.feedback,
                           user_ref="U-" + hashlib.md5(uid.encode()).hexdigest()[:6], total_ms=t.get("total_ms"),
                           answer_model=t.get("models", {}).get("answer"), created_at=a.created_at)

    def questions(self, kind="all", limit=200):
        keep = {"all": lambda a: True, "not_found": lambda a: a.status == "not_found", "down": lambda a: a.feedback == "down",
                "slow": lambda a: (self.people.traces.get(a.id) or {}).get("total_ms", 0) > 30000}[kind]
        return [self._question(*x) for x in self._answers() if keep(x[2])][:limit]

    def question(self, message_id):
        for uid, q, a in self._answers():
            if a.id == message_id:
                t = self.people.traces.get(a.id) or {}
                return QuestionDetail(**self._question(uid, q, a).model_dump(), answer=a.text, citations=a.citations,
                                      steps=t.get("steps", []), models=t.get("models", {}),
                                      search_question=t.get("search_question"), candidates=t.get("candidates", 0),
                                      shown=t.get("shown", []), selected=t.get("selected", []), attempts=t.get("attempts", 0))
        return None

    def asker_email(self, message_id):
        uid = next((u for u, _, a in self._answers() if a.id == message_id), None)
        return self.people.users[uid].email if uid else None
