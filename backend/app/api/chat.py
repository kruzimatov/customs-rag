"""Asking a question in a saved chat: runs the graph, stores the question and the reply with their citations."""
import logging
import uuid
from datetime import UTC, datetime

import openai

from app import graph, keys
from app.api import openrouter
from app.api.errors import ApiError
from app.api.schemas import Exchange, Message
from app.api.settings import TITLE_CHARS
from app.api.store import Store
from app.state import Sentence

log = logging.getLogger(__name__)
KEY_ERRORS = {  # OpenRouter status: what the user must fix
    401: (400, "key_invalid", "OpenRouter не принял ваш ключ, подключите его заново"),
    402: (402, "key_no_credit", "На балансе OpenRouter закончились средства"),
    429: (429, "rate_limited", "OpenRouter просит подождать, повторите через минуту"),
}


class Rag:
    """The compiled graph; a chat id is its LangGraph thread_id."""

    def __init__(self, compiled):
        self.compiled = compiled

    def ask(self, question: str, conversation_id: str) -> dict:
        return graph.ask(self.compiled, question, conversation_id)

    def forget(self, conversation_id: str) -> None:
        self.compiled.checkpointer.delete_thread(conversation_id)


def title_of(question: str) -> str:
    text = " ".join(question.split())
    return text if len(text) <= TITLE_CHARS else text[: TITLE_CHARS - 1].rstrip() + "…"


def ask(store: Store, rag: Rag, user_id: str, conversation_id: str, question: str) -> Exchange:
    if store.conversation(user_id, conversation_id) is None:
        raise ApiError(404, "not_found", "Чат не найден")
    encrypted = store.key(user_id)
    if encrypted is None:
        raise ApiError(400, "key_missing", "Подключите ключ OpenRouter")
    asked_at = datetime.now(UTC)
    token = keys.user_key.set(openrouter.decrypt(encrypted))
    try:
        r = rag.ask(question, conversation_id)
    except openai.APIStatusError as e:
        log.warning("OpenRouter answered %s for conversation %s", e.status_code, conversation_id)
        raise (ApiError(*KEY_ERRORS[e.status_code]) if e.status_code in KEY_ERRORS else _failed()) from None
    except Exception:
        log.exception("graph failed for conversation %s", conversation_id)
        raise _failed() from None
    finally:
        keys.user_key.reset(token)
    sentences = [Sentence(**s) for s in r["answer"]]
    ids = list(dict.fromkeys(i for s in sentences for i in s.citation_ids))
    citations = store.citations(ids)
    if len(citations) != len(ids):
        log.warning("cited ids missing from the corpus: %s", sorted(set(ids) - {c.id for c in citations}))
    q = Message(id=str(uuid.uuid4()), role="user", created_at=asked_at, status=None, text=question,
                sentences=[], citations=[], feedback=None)
    a = Message(id=str(uuid.uuid4()), role="assistant", created_at=datetime.now(UTC), status=r["status"],
                text=r["text"], sentences=sentences, citations=citations, feedback=None)
    conversation = store.add_exchange(conversation_id, q, a, title_of(question))
    return Exchange(question=q, answer=a, conversation=conversation)


def _failed() -> ApiError:
    return ApiError(502, "backend_error", "Не удалось получить ответ, попробуйте ещё раз")
