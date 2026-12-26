"""In-memory stand-in for app.api.admin_store.AdminStore with the same methods, so admin route tests need no database."""
from datetime import UTC, datetime

from app.api.admin_schemas import DocumentRow, Job, VersionInfo
from ingest.chunker import chunk_text


class FakeAdminStore:
    def __init__(self, live: dict[str, dict[str, tuple[str, str]]] | None = None):
        self.live = live or {}  # lex_id -> {пункт id: (path, text)}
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

    def feedback(self, limit=100):
        return []
