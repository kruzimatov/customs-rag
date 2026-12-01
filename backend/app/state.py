from typing import Annotated, Literal, TypedDict

from langchain_core.documents import Document
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field


class Rewrite(BaseModel):
    question: str = Field(description="Standalone search question in Russian")
    clarification: str | None = Field(description="One short question to the user if the request is too vague, else null")


class Ranking(BaseModel):
    ids: list[str] = Field(description="пункт IDs that best answer the question, best first")


class Gaps(BaseModel):
    queries: list[str] = Field(description="One short Russian search query per asked thing the пункты do not state; empty if they state everything")


class Lines(BaseModel):
    lines: list[int]


class Sentence(BaseModel):
    text: str
    citation_ids: list[str]


class Answer(BaseModel):
    found: bool = Field(description="False if the provided пункты do not answer the question")
    sentences: list[Sentence]


Verdict = Literal["sufficient", "ambiguous_query", "not_in_context"]


class DecisionItem(BaseModel):
    item: str = Field(description="One thing the question asks for (rule, amount, fee, date, deadline, document, step), in Russian")
    ids: list[str] = Field(description="IDs of every shown пункт that states this thing for the user's case; empty if none")


class Decision(BaseModel):
    verdict: Verdict = Field(description="Whether the пункты answer the question for the user's situation")
    clarification: str | None = Field(description="One short question in Russian when verdict is ambiguous_query, else null")
    items: list[DecisionItem]


class State(TypedDict, total=False):
    messages: Annotated[list, add_messages]  # chat history, kept per conversation_id
    question: str
    clarification: str | None
    docs: list[Document]
    candidates: list[str]  # hybrid pool before the reranker, kept for eval traces
    selected: list[str]  # пункт IDs the decide step backed the answer with; generate cites only these
    answer: list[dict]
    status: str  # answered | not_found | clarification_needed
    feedback: str
    attempts: int
