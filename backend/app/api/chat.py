"""Asking a question in a saved chat: runs the graph, stores the question and the reply with their citations."""
import json
import logging
import queue
import threading
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import openai

from app import graph, keys
from app.api import openrouter
from app.api.errors import ApiError
from app.api.schemas import Exchange, Message
from app.api.cost import CostMeter
from app.api.settings import DAILY_LIMIT_USD, SERVER_KEY, TITLE_CHARS
from app.api.store import Store
from app.state import Sentence

log = logging.getLogger(__name__)
KEY_ERRORS = {  # OpenRouter status: what the user must fix
    401: (400, "key_invalid", "OpenRouter не принял ваш ключ, подключите его заново"),
    402: (402, "key_no_credit", "На балансе OpenRouter закончились средства"),
    429: (429, "rate_limited", "OpenRouter просит подождать, повторите через минуту"),
}


class Cancelled(Exception):
    """The browser hung up (stop button): end the run before its next step and save nothing."""


class Rag:
    """The compiled graph; a chat id is its LangGraph thread_id."""

    def __init__(self, compiled):
        self.compiled = compiled

    def ask(self, question: str, conversation_id: str, on_stage=None, callbacks=None) -> dict:
        return graph.ask(self.compiled, question, conversation_id, on_stage, callbacks)

    def forget(self, conversation_id: str) -> None:
        self.compiled.checkpointer.delete_thread(conversation_id)


def title_of(question: str) -> str:
    text = " ".join(question.split())
    return text if len(text) <= TITLE_CHARS else text[: TITLE_CHARS - 1].rstrip() + "…"


def ask(store: Store, rag: Rag, user_id: str, conversation_id: str, question: str, on_stage=None,
        cancelled: threading.Event | None = None) -> Exchange:
    encrypted = _ready(store, user_id, conversation_id)
    asked_at = datetime.now(UTC)
    meter = CostMeter()
    # no own key: None here makes keys.openrouter() fall back to the server key in .env
    token = keys.user_key.set(openrouter.decrypt(encrypted) if encrypted else None)
    try:
        r = rag.ask(question, conversation_id, on_stage, [meter])
    except Cancelled:
        raise
    except openai.APIStatusError as e:
        log.warning("OpenRouter answered %s for conversation %s (server key: %s)", e.status_code, conversation_id,
                    encrypted is None)
        if encrypted is None and e.status_code in (401, 402):  # the server key itself is out of credit or revoked
            raise _limit() from None
        raise (ApiError(*KEY_ERRORS[e.status_code]) if e.status_code in KEY_ERRORS else _failed()) from None
    except Exception:
        log.exception("graph failed for conversation %s", conversation_id)
        raise _failed() from None
    finally:
        keys.user_key.reset(token)
    if cancelled is not None and cancelled.is_set():
        raise Cancelled
    sentences = [Sentence(**s) for s in r["answer"]]
    ids = list(dict.fromkeys(i for s in sentences for i in s.citation_ids))
    citations = store.citations(ids)
    if len(citations) != len(ids):
        log.warning("cited ids missing from the corpus: %s", sorted(set(ids) - {c.id for c in citations}))
    q = Message(id=str(uuid.uuid4()), role="user", created_at=asked_at, status=None, text=question,
                sentences=[], citations=[], feedback=None)
    a = Message(id=str(uuid.uuid4()), role="assistant", created_at=datetime.now(UTC), status=r["status"],
                text=r["text"], sentences=sentences, citations=citations, feedback=None)
    # cost is stored only when the server key paid: it is what the daily limit counts
    conversation = store.add_exchange(conversation_id, q, a, title_of(question),
                                      meter.total() if encrypted is None else None, r.get("trace"))
    return Exchange(question=q, answer=a, conversation=conversation)


def _ready(store: Store, user_id: str, conversation_id: str) -> bytes | None:
    """The user's encrypted key once the chat is theirs; None means the server key pays (only with a daily limit)."""
    if store.conversation(user_id, conversation_id) is None:
        raise ApiError(404, "not_found", "Чат не найден")
    encrypted = store.key(user_id)
    if encrypted is not None:
        return encrypted
    if not SERVER_KEY:
        raise ApiError(400, "key_missing", "Подключите ключ OpenRouter")
    # ponytail: questions running at the same moment can pass the check together and overshoot by a few cents;
    # the credit limit set on the key in OpenRouter is the hard stop
    if store.server_cost_today() >= DAILY_LIMIT_USD:
        raise _limit()
    return None


def _limit() -> ApiError:
    return ApiError(429, "daily_limit", "Дневной лимит демо исчерпан, подключите свой ключ OpenRouter или зайдите завтра")


def ask_stream(store: Store, rag: Rag, user_id: str, conversation_id: str, question: str,
               cancelled: threading.Event) -> Iterator[str]:
    """ask() as NDJSON lines: {"type":"stage"} while it works, then {"type":"done"} or {"type":"error"}.

    Ownership and key are checked before the stream starts, so those errors keep their HTTP status.
    Setting `cancelled` (the client hung up) stops the run before its next step; nothing is saved."""
    _ready(store, user_id, conversation_id)
    events: queue.Queue[dict | None] = queue.Queue()

    def stage(name: str) -> None:
        if cancelled.is_set():
            raise Cancelled
        events.put({"type": "stage", "stage": name})

    def work() -> None:
        try:
            exchange = ask(store, rag, user_id, conversation_id, question, on_stage=stage, cancelled=cancelled)
            events.put({"type": "done", "exchange": exchange.model_dump(mode="json")})
        except Cancelled:
            log.info("question stopped by the user in conversation %s", conversation_id)
        except ApiError as e:
            events.put({"type": "error", "status": e.status, "error": e.error.model_dump()})
        except Exception:
            log.exception("streamed question failed for conversation %s", conversation_id)
            e = _failed()
            events.put({"type": "error", "status": e.status, "error": e.error.model_dump()})
        finally:
            events.put(None)

    threading.Thread(target=work, daemon=True).start()  # ponytail: one thread per question; a pool if load grows
    return (json.dumps(event, ensure_ascii=False) + "\n" for event in iter(events.get, None))


def _failed() -> ApiError:
    return ApiError(502, "backend_error", "Не удалось получить ответ, попробуйте ещё раз")
