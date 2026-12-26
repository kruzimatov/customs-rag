"""Request and response shapes of the admin API (/api/v1/admin)."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

VersionStatus = Literal["draft", "published", "superseded"]
VersionSource = Literal["lex_url", "docx", "import"]
JobState = Literal["queued", "running", "done", "failed"]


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
    created_at: datetime
