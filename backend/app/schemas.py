from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.state import Sentence


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(None, max_length=100, description="Send it back to ask a follow-up")
    as_of_date: date | None = Field(None, description="Accepted, not applied yet")


class Citation(BaseModel):
    id: str
    path: str
    source_url: str


class AskResponse(BaseModel):
    conversation_id: str
    status: Literal["answered", "not_found", "clarification_needed"]
    answer: str
    sentences: list[Sentence]
    citations: list[Citation]
    notes: list[str] = []
