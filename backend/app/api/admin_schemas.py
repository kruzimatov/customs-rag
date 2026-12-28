"""Request and response shapes of the admin API (/api/v1/admin)."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.api.schemas import Citation

VersionStatus = Literal["draft", "published", "superseded"]
VersionSource = Literal["lex_url", "docx", "import"]
JobState = Literal["queued", "running", "done", "failed"]
AuditAction = Literal["draft_added", "published", "publish_failed", "hidden", "shown", "role_changed", "blocked", "unblocked",
                      "user_revealed"]
FeedbackKind = Literal["all", "down", "unanswered"]
QuestionKind = Literal["all", "slow", "not_found", "down"]


class AddLink(BaseModel):
    url: str = Field(min_length=10, max_length=500)


class Upload(BaseModel):
    lex_id: str = Field(pattern=r"^[0-9]{1,10}$")
    filename: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=4, max_length=12_000_000)  # about 8 MB of file


class Searchable(BaseModel):
    searchable: bool


class DocumentRow(BaseModel):
    lex_id: str
    title: str
    status: str
    searchable: bool
    chunk_count: int
    version: int | None
    updated_at: datetime | None


class VersionInfo(BaseModel):
    id: str
    lex_id: str
    version: int
    status: VersionStatus
    source: VersionSource
    created_by: str | None  # email
    created_at: datetime
    published_at: datetime | None


class DocumentDetail(BaseModel):
    document: DocumentRow | None  # None: a new act with drafts only
    versions: list[VersionInfo]


class PreviewChunk(BaseModel):
    id: str
    path: str
    text: str
    inferred: bool
    change: Literal["added", "changed", "same"]


class Preview(BaseModel):
    version: VersionInfo
    title: str
    status: str
    entry_into_force: date | None
    chunks: list[PreviewChunk]
    removed: list[str]  # live пункт IDs the version no longer has
    warnings: list[str]


class Job(BaseModel):
    id: str
    kind: Literal["fetch", "publish"]
    version_id: str | None
    lex_id: str | None
    state: JobState
    progress: int
    error: str | None
    created_by: str | None  # email
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class UsageDay(BaseModel):
    day: date
    questions: int
    cost_usd: float


class Usage(BaseModel):
    days: list[UsageDay]
    limit_usd: float | None


class FeedbackRow(BaseModel):
    message_id: str
    question: str | None
    answer: str
    status: str | None
    feedback: str | None
    comment: str | None
    user_email: str | None
    citations: list[Citation]
    created_at: datetime


class OverviewDay(BaseModel):
    day: date
    answered: int
    not_found: int
    clarification: int


class Overview(BaseModel):
    days: int  # the period every count covers
    questions: int
    answered: int
    not_found: int
    clarification: int
    feedback_up: int
    feedback_down: int
    active_users: int
    new_users: int
    total_users: int
    median_seconds: float | None  # question to answer
    cost_usd: float
    documents: int
    hidden_documents: int
    per_day: list[OverviewDay]
    unanswered: list[FeedbackRow]  # newest questions the chatbot could not answer


class UserRow(BaseModel):
    id: str
    email: str
    name: str | None
    surname: str | None
    role: Literal["user", "admin"]
    blocked: bool
    questions: int
    last_active: datetime | None
    created_at: datetime


class UserPatch(BaseModel):
    role: Literal["user", "admin"] | None = None
    blocked: bool | None = None


class AuditRow(BaseModel):
    id: int
    actor: str | None  # email
    action: AuditAction
    target: str
    detail: str | None
    created_at: datetime


class QuestionRow(BaseModel):
    """One answered question in the log. The asker is a stable pseudonym; the email needs an audited reveal."""
    message_id: str
    question: str | None
    status: str | None
    feedback: str | None
    user_ref: str
    total_ms: int | None  # None: answered before the log existed
    answer_model: str | None
    created_at: datetime


class QuestionStep(BaseModel):
    step: str
    ms: int


class QuestionDetail(QuestionRow):
    answer: str
    citations: list[Citation]
    steps: list[QuestionStep]
    models: dict[str, str]
    search_question: str | None  # the rewritten question search used
    candidates: int  # hybrid search pool before the 12 were chosen
    shown: list[str]  # пункты the model read
    selected: list[str]  # пункты the decide step backed the answer with
    attempts: int


class Revealed(BaseModel):
    email: str
