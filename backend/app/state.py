from typing import Annotated, TypedDict

from langchain_core.documents import Document
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field


class Rewrite(BaseModel):
    question: str = Field(description="Standalone search question in Russian")
    clarification: str | None = Field(description="One short question to the user if the request is too vague, else null")


class Ranking(BaseModel):
    ids: list[str] = Field(description="пункт IDs that best answer the question, best first")


class Sentence(BaseModel):
    text: str
    citation_ids: list[str]


class Answer(BaseModel):
    found: bool = Field(description="False if the provided пункты do not answer the question")
    sentences: list[Sentence]


class State(TypedDict, total=False):
    messages: Annotated[list, add_messages]  # chat history, kept per conversation_id
    question: str
    clarification: str | None
    docs: list[Document]
    candidates: list[str]  # hybrid pool before the reranker, kept for eval traces
    answer: list[dict]
    status: str  # answered | not_found | clarification_needed
    feedback: str
    attempts: int
