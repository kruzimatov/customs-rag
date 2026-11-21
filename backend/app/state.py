from typing import Annotated, Literal, TypedDict

from langchain_core.documents import Document
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field, create_model


class Rewrite(BaseModel):
    question: str = Field(description="Standalone search question in Russian")
    clarification: str | None = Field(description="One short question to the user if the request is too vague, else null")


class SplitRewrite(Rewrite):
    parts: list[str] = Field(description="1 to 3 standalone search questions in Russian, one per separate thing asked; one line for a one-topic question")


class Ranking(BaseModel):
    ids: list[str] = Field(description="пункт IDs that best answer the question, best first")


class Selection(BaseModel):
    needs: list[str] = Field(description="Each separate fact, condition, number or step the question asks for, in Russian")
    ids: list[str] = Field(description="пункт IDs that together cover every need, most important first")


class Gaps(BaseModel):
    queries: list[str] = Field(description="One short Russian search query per asked thing the пункты do not state; empty if they state everything")


class Sentence(BaseModel):
    text: str
    citation_ids: list[str]


class Answer(BaseModel):
    found: bool = Field(description="False if the provided пункты do not answer the question")
    sentences: list[Sentence]


class Evidence(BaseModel):
    id: str = Field(description="пункт ID exactly as shown in square brackets")
    quote: str = Field(description="Words copied exactly from that пункт that support the sentence")


class QuotedSentence(BaseModel):
    text: str
    evidence: list[Evidence]


Verdict = Literal["sufficient", "ambiguous_query", "not_in_context"]


def answer_schema(quote: bool, check: bool) -> type[BaseModel]:
    """Answer when both switches are off; otherwise the same shape with quoted evidence and/or a sufficiency verdict first."""
    if not (quote or check):
        return Answer
    head = {"verdict": (Verdict, Field(description="Whether the пункты answer the question for the user's situation")),
            "clarification": (str | None, Field(description="One short question in Russian when verdict is ambiguous_query, else null"))
            } if check else {"found": (bool, Answer.model_fields["found"])}
    return create_model("CheckedAnswer" if check else "QuotedAnswer", **head,
                        sentences=(list[QuotedSentence if quote else Sentence], ...))


class DecisionItem(BaseModel):
    item: str = Field(description="One thing the question asks for (rule, amount, fee, date, deadline, document, step), in Russian")
    ids: list[str] = Field(description="IDs of every shown пункт that states this thing for the user's case; empty if none")


class Decision(BaseModel):
    verdict: Verdict = Field(description="Whether the пункты answer the question for the user's situation")
    clarification: str | None = Field(description="One short question in Russian when verdict is ambiguous_query, else null")
    items: list[DecisionItem]


class QuotedDecisionItem(BaseModel):
    item: str = DecisionItem.model_fields["item"]
    evidence: list[Evidence] = Field(description="Each shown пункт that states this thing, with the words copied from it; empty if none")


class QuotedDecision(BaseModel):
    verdict: Verdict = Decision.model_fields["verdict"]
    clarification: str | None = Decision.model_fields["clarification"]
    items: list[QuotedDecisionItem]


class State(TypedDict, total=False):
    messages: Annotated[list, add_messages]  # chat history, kept per conversation_id
    question: str
    parts: list[str]  # sub-questions searched separately (SPLIT_SEARCH=1); empty or one: a single search
    clarification: str | None
    docs: list[Document]
    candidates: list[str]  # hybrid pool before the reranker, kept for eval traces
    selected: list[str]  # пункт IDs the decide step backed the answer with; generate cites only these
    answer: list[dict]
    status: str  # answered | not_found | clarification_needed
    feedback: str
    attempts: int
