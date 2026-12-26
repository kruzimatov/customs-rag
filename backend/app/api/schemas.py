"""Request and response shapes of API v1; field for field the same as openapi.yaml in the UI repo."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.state import Sentence

EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
AnswerStatus = Literal["answered", "not_found", "clarification_needed"]
Rating = Literal["up", "down"]
ErrorCode = Literal[
    "unauthenticated", "csrf_failed", "code_invalid", "code_expired", "key_missing", "key_invalid",
    "key_no_credit", "rate_limited", "too_long", "not_found", "backend_error", "forbidden", "invalid_document", "daily_limit",
]


class EmailStart(BaseModel):
    email: str = Field(max_length=254, pattern=EMAIL)


class EmailVerify(EmailStart):
    code: str = Field(pattern=r"^[0-9]{6}$")


class Profile(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    surname: str | None = Field(None, max_length=80)


class KeyInput(BaseModel):
    key: str = Field(min_length=20, max_length=200)


class KeyStatus(BaseModel):
    connected: bool
    last4: str | None
    server: bool = False  # no own key needed: the server key answers within the daily limit


class Me(BaseModel):
    id: str
    email: str
    name: str | None
    surname: str | None
    avatar_url: str | None
    key: KeyStatus
    role: Literal["user", "admin"]
    csrf_token: str


class Conversation(BaseModel):
    id: str
    title: str
    updated_at: datetime


class ConversationRename(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class Citation(BaseModel):
    id: str = Field(description="пункт ID, e.g. lex-2876352/main/st-300")
    act_title: str
    path: str
    text: str
    act_status: Literal["in_force", "repealed"]
    entry_into_force: date | None
    source_url: str


class Message(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    created_at: datetime
    status: AnswerStatus | None
    text: str
    sentences: list[Sentence]
    citations: list[Citation]
    feedback: Rating | None


class Exchange(BaseModel):
    question: Message
    answer: Message
    conversation: Conversation


class Feedback(BaseModel):
    rating: Rating
    comment: str | None = Field(None, max_length=1000)


class Error(BaseModel):
    code: ErrorCode
    message: str
