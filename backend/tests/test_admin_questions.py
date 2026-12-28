"""Question log: every answer with its step times, the asker as a pseudonym, and an audited reveal of the email."""
from langchain_core.documents import Document

from app import graph
from app.api import openrouter
from app.api.deps import get_rag
from app.main import app
from tests.test_admin import ADMIN, _admin, env  # noqa: F401  (fixture)
from tests.test_api import USER_KEY, FakeRag

TRACE = {"total_ms": 41000, "steps": [{"step": "retrieve", "ms": 900}, {"step": "generate", "ms": 30000}],
         "models": {"chat": "qwen", "answer": "qwen", "embed": "BAAI/bge-m3"}, "search_question": "q", "candidates": 250,
         "shown": ["a/1", "a/2"], "selected": ["a/2"], "attempts": 1}


def _ask(client):
    chat = client.post("/api/v1/conversations").json()
    return client.post(f"/api/v1/conversations/{chat['id']}/messages", json={"question": "Сколько валюты можно вывезти?"})


def test_log_lists_answers_without_the_email_and_reveal_is_audited(env, caplog):
    client, store, admin = env
    me = _admin(client, caplog, store)
    store.set_key(me["id"], openrouter.encrypt(USER_KEY), USER_KEY[-4:])
    rag = FakeRag()
    rag.reply = {**rag.reply, "trace": TRACE}
    app.dependency_overrides[get_rag] = lambda: rag
    answer = _ask(client).json()["answer"]

    rows = client.get(f"{ADMIN}/questions").json()
    assert [r["message_id"] for r in rows] == [answer["id"]]
    assert rows[0]["total_ms"] == 41000 and rows[0]["answer_model"] == "qwen"
    assert rows[0]["user_ref"].startswith("U-") and me["email"].lower() not in str(rows).lower()
    assert [r["message_id"] for r in client.get(f"{ADMIN}/questions?kind=slow").json()] == [answer["id"]]
    assert client.get(f"{ADMIN}/questions?kind=not_found").json() == []

    detail = client.get(f"{ADMIN}/questions/{answer['id']}").json()
    assert detail["steps"][1] == {"step": "generate", "ms": 30000} and detail["candidates"] == 250
    assert client.get(f"{ADMIN}/questions/nope").status_code == 404

    assert client.post(f"{ADMIN}/questions/{answer['id']}/reveal").json()["email"].lower() == me["email"].lower()
    assert admin.log[0].action == "user_revealed" and admin.log[0].target.lower() == me["email"].lower()


def test_trace_counts_search_only_when_it_ran():
    docs = [Document(page_content="t", metadata={"id": "a/1"})]
    state = {"question": "q", "candidates": ["a/1", "a/2"], "docs": docs, "selected": ["a/1"], "attempts": 1}
    ran = graph.trace(state, [{"step": "rewrite", "ms": 5}, {"step": "retrieve", "ms": 7}, {"step": "decide", "ms": 9}], 30)
    assert (ran["candidates"], ran["shown"], ran["selected"], ran["total_ms"]) == (2, ["a/1"], ["a/1"], 30)
    asked_back = graph.trace(state, [{"step": "rewrite", "ms": 5}, {"step": "clarify", "ms": 1}], 6)
    assert (asked_back["candidates"], asked_back["shown"], asked_back["selected"]) == (0, [], [])
