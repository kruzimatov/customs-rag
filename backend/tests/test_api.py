"""API v1 routes against FakeStore and a fake graph: sign-in, sessions, CSRF, chats, asking, feedback."""
import logging
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

import httpx
import openai

from app import keys
from app.api import chat, limits, openrouter
from app.api.deps import get_rag, get_store
from app.api.schemas import Citation
from app.api.settings import CODE_MAX_TRIES, NEW_CHAT_TITLE
from app.main import app
from tests.fake_store import FakeStore

V1 = "/api/v1"
USER_KEY = "sk-or-v1-0123456789abcdef"
EMAIL = "User@Example.com"
CORPUS = {i: Citation(id=i, act_title="Таможенный кодекс", path=f"Статья {n}", text=f"Текст {n}", act_status="in_force",
                      entry_into_force=None, source_url="https://lex.uz/docs/1") for n, i in enumerate(["a/1", "a/2"])}


class FakeRag:
    def __init__(self):
        self.reply = {"status": "answered", "text": "x", "answer": [
            {"text": "Первое.", "citation_ids": ["a/2"]}, {"text": "Второе.", "citation_ids": ["a/1", "a/2"]}]}
        self.forgotten: list[str] = []
        self.keys_seen: list[str | None] = []

    def ask(self, question, conversation_id, on_stage=None, callbacks=None):
        for stage in ("understand", "search") if on_stage else ():
            on_stage(stage)
        self.keys_seen.append(keys.user_key.get())
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply

    def forget(self, conversation_id):
        self.forgotten.append(conversation_id)


@pytest.fixture
def env(caplog):
    store, rag = FakeStore(CORPUS), FakeRag()
    app.dependency_overrides = {get_store: lambda: store, get_rag: lambda: rag}
    for limiter in (limits.ask, limits.auth):
        limiter.hits.clear()
    yield TestClient(app), store, rag
    app.dependency_overrides = {}


def _code(caplog) -> str:
    return next(r.args[1] for r in reversed(caplog.records) if r.name == "app.api.mail")


def sign_in(client, caplog, email=EMAIL, store=None):
    """Signs in; with store given, also connects the key USER_KEY."""
    caplog.set_level(logging.WARNING, logger="app.api.mail")
    assert client.post(f"{V1}/auth/email/start", json={"email": email}).status_code == 204
    r = client.post(f"{V1}/auth/email/verify", json={"email": email, "code": _code(caplog)})
    assert r.status_code == 200
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    if store is not None:
        store.set_key(r.json()["id"], openrouter.encrypt(USER_KEY), USER_KEY[-4:])
    return r


def test_email_sign_in_sets_an_http_only_session(env, caplog):
    client, store, _ = env
    r = sign_in(client, caplog)
    me = r.json()
    assert me["email"] == EMAIL.lower() and me["key"] == {"connected": False, "last4": None, "server": False}
    cookie = r.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Path=/api" in cookie
    assert client.get(f"{V1}/me").json()["id"] == me["id"]
    assert not store.codes, "a used code is deleted"


def test_second_code_within_a_minute_is_rate_limited(env, caplog):
    client, _, _ = env
    caplog.set_level(logging.WARNING, logger="app.api.mail")
    client.post(f"{V1}/auth/email/start", json={"email": EMAIL})
    r = client.post(f"{V1}/auth/email/start", json={"email": EMAIL})
    assert (r.status_code, r.json()["code"]) == (429, "rate_limited")


def test_wrong_code_is_deleted_after_max_tries(env, caplog):
    client, store, _ = env
    caplog.set_level(logging.WARNING, logger="app.api.mail")
    client.post(f"{V1}/auth/email/start", json={"email": EMAIL})
    good = _code(caplog)
    bad = "000000" if good != "000000" else "111111"
    for _ in range(CODE_MAX_TRIES):
        r = client.post(f"{V1}/auth/email/verify", json={"email": EMAIL, "code": bad})
        assert r.json()["code"] == "code_invalid"
    assert client.post(f"{V1}/auth/email/verify", json={"email": EMAIL, "code": good}).status_code == 400


def test_expired_code(env, caplog):
    client, store, _ = env
    caplog.set_level(logging.WARNING, logger="app.api.mail")
    client.post(f"{V1}/auth/email/start", json={"email": EMAIL})
    store.codes[EMAIL.lower()].expires_at = datetime.now(UTC) - timedelta(seconds=1)
    r = client.post(f"{V1}/auth/email/verify", json={"email": EMAIL, "code": _code(caplog)})
    assert r.json()["code"] == "code_expired"


def test_routes_need_a_session_and_writes_need_csrf(env, caplog):
    client, _, _ = env
    assert client.get(f"{V1}/conversations").json()["code"] == "unauthenticated"
    sign_in(client, caplog)
    r = client.post(f"{V1}/conversations", headers={"X-CSRF-Token": "wrong"})
    assert (r.status_code, r.json()["code"]) == (403, "csrf_failed")


def test_ask_saves_the_exchange_with_citations_in_first_cited_order(env, caplog):
    client, store, rag = env
    sign_in(client, caplog, store=store)
    cid = client.post(f"{V1}/conversations").json()["id"]
    r = client.post(f"{V1}/conversations/{cid}/messages", json={"question": "  Какие   документы нужны?  "}).json()
    assert [c["id"] for c in r["answer"]["citations"]] == ["a/2", "a/1"]
    assert all(s["citation_ids"] for s in r["answer"]["sentences"])
    assert r["conversation"]["title"] == "Какие документы нужны?"
    saved = client.get(f"{V1}/conversations/{cid}/messages").json()
    assert [m["role"] for m in saved] == ["user", "assistant"] and saved[1] == r["answer"]
    assert rag.keys_seen == [USER_KEY] and keys.user_key.get() is None, "the user's key is used, then cleared"


def test_graph_failure_is_a_502_and_saves_nothing(env, caplog):
    client, store, rag = env
    sign_in(client, caplog, store=store)
    cid = client.post(f"{V1}/conversations").json()["id"]
    rag.reply = TimeoutError("model timed out")
    r = client.post(f"{V1}/conversations/{cid}/messages", json={"question": "Вопрос"})
    assert (r.status_code, r.json()["code"]) == (502, "backend_error")
    assert store.messages(cid) == [] and store.conversation(next(iter(store.users)), cid).title == NEW_CHAT_TITLE


def test_too_long_question(env, caplog):
    client, store, _ = env
    sign_in(client, caplog, store=store)
    cid = client.post(f"{V1}/conversations").json()["id"]
    r = client.post(f"{V1}/conversations/{cid}/messages", json={"question": "x" * 2001})
    assert (r.status_code, r.json()["code"]) == (400, "too_long")


def test_other_users_chats_are_not_found(env, caplog):
    client, store, _ = env
    sign_in(client, caplog, store=store)
    cid = client.post(f"{V1}/conversations").json()["id"]
    answer = client.post(f"{V1}/conversations/{cid}/messages", json={"question": "Вопрос"}).json()["answer"]
    other = TestClient(app)
    sign_in(other, caplog, "other@example.com")
    assert other.get(f"{V1}/conversations").json() == []
    assert other.get(f"{V1}/conversations/{cid}/messages").status_code == 404
    assert other.patch(f"{V1}/conversations/{cid}", json={"title": "x"}).status_code == 404
    assert other.delete(f"{V1}/conversations/{cid}").status_code == 404
    assert other.put(f"{V1}/messages/{answer['id']}/feedback", json={"rating": "up"}).status_code == 404


def test_rename_feedback_and_delete(env, caplog):
    client, store, rag = env
    sign_in(client, caplog, store=store)
    cid = client.post(f"{V1}/conversations").json()["id"]
    answer = client.post(f"{V1}/conversations/{cid}/messages", json={"question": "Вопрос"}).json()["answer"]
    assert client.patch(f"{V1}/conversations/{cid}", json={"title": "Мой чат"}).json()["title"] == "Мой чат"
    assert client.put(f"{V1}/messages/{answer['id']}/feedback", json={"rating": "down"}).status_code == 204
    assert client.get(f"{V1}/conversations/{cid}/messages").json()[1]["feedback"] == "down"
    assert client.delete(f"{V1}/conversations/{cid}").status_code == 204
    assert rag.forgotten == [cid] and client.get(f"{V1}/conversations").json() == []


def test_logout_and_account_deletion(env, caplog):
    client, store, rag = env
    sign_in(client, caplog)
    cid = client.post(f"{V1}/conversations").json()["id"]
    assert client.delete(f"{V1}/me").status_code == 204
    assert rag.forgotten == [cid] and not store.users
    sign_in(client, caplog, "again@example.com")
    assert client.post(f"{V1}/auth/logout").status_code == 204
    assert client.get(f"{V1}/me").status_code == 401


def test_asking_without_a_key(env, caplog):
    client, _, rag = env
    sign_in(client, caplog)
    cid = client.post(f"{V1}/conversations").json()["id"]
    r = client.post(f"{V1}/conversations/{cid}/messages", json={"question": "Вопрос"})
    assert (r.status_code, r.json()["code"]) == (400, "key_missing") and rag.keys_seen == []


@pytest.mark.parametrize("status, code", [(401, "key_invalid"), (402, "key_no_credit"), (500, "backend_error")])
def test_openrouter_errors_tell_the_user_what_to_fix(env, caplog, status, code):
    client, store, rag = env
    sign_in(client, caplog, store=store)
    cid = client.post(f"{V1}/conversations").json()["id"]
    response = httpx.Response(status, request=httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions"))
    rag.reply = openai.APIStatusError("x", response=response, body=None)
    assert client.post(f"{V1}/conversations/{cid}/messages", json={"question": "Вопрос"}).json()["code"] == code
    assert keys.user_key.get() is None


def _openrouter_answers(monkeypatch, status):
    monkeypatch.setattr(openrouter.httpx, "get", lambda url, **kw: httpx.Response(status, request=httpx.Request("GET", url)))


def test_pasted_key_is_checked_stored_encrypted_and_removable(env, caplog, monkeypatch):
    client, store, _ = env
    me = sign_in(client, caplog).json()
    _openrouter_answers(monkeypatch, 401)
    assert client.put(f"{V1}/openrouter/key", json={"key": USER_KEY}).json()["code"] == "key_invalid"
    _openrouter_answers(monkeypatch, 200)
    assert client.put(f"{V1}/openrouter/key", json={"key": f" {USER_KEY} "}).json() == {"connected": True, "last4": "cdef", "server": False}
    assert USER_KEY.encode() not in store.keys[me["id"]] and openrouter.decrypt(store.keys[me["id"]]) == USER_KEY
    assert client.get(f"{V1}/me").json()["key"]["last4"] == "cdef"
    assert client.delete(f"{V1}/openrouter/key").status_code == 204
    assert client.get(f"{V1}/me").json()["key"] == {"connected": False, "last4": None, "server": False} and store.keys[me["id"]] is None


def test_openrouter_connect_round_trip(env, caplog, monkeypatch):
    client, store, _ = env
    sign_in(client, caplog)
    r = client.get(f"{V1}/openrouter/connect", follow_redirects=False)
    assert r.status_code == 302 and "code_challenge_method=S256" in r.headers["location"]
    seen = {}
    monkeypatch.setattr(openrouter, "exchange", lambda code, verifier: seen.update(code=code, verifier=verifier) or USER_KEY)
    r = client.get(f"{V1}/openrouter/callback?code=abc", follow_redirects=False)
    assert r.headers["location"].endswith("/") and seen["code"] == "abc" and seen["verifier"]
    assert client.get(f"{V1}/me").json()["key"]["last4"] == "cdef"


def test_openrouter_callback_without_the_verifier_cookie_is_refused(env, caplog, monkeypatch):
    client, store, _ = env
    sign_in(client, caplog)
    monkeypatch.setattr(openrouter, "exchange", lambda code, verifier: USER_KEY)
    r = client.get(f"{V1}/openrouter/callback?code=abc", follow_redirects=False)
    assert r.headers["location"].endswith("/connect?error=openrouter") and not store.keys


def test_asking_is_limited_per_user(env, caplog, monkeypatch):
    client, store, _ = env
    monkeypatch.setattr(limits.ask, "count", 2)
    sign_in(client, caplog, store=store)
    cid = client.post(f"{V1}/conversations").json()["id"]
    codes = [client.post(f"{V1}/conversations/{cid}/messages", json={"question": "Вопрос"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_sign_in_calls_are_limited_per_ip(env, monkeypatch):
    client, _, _ = env
    monkeypatch.setattr(limits.auth, "count", 2)
    codes = [client.post(f"{V1}/auth/email/verify", json={"email": EMAIL, "code": "123456"}).status_code for _ in range(3)]
    assert codes == [400, 400, 429]


def test_cors_allows_only_the_web_app_origin(env):
    client, _, _ = env
    preflight = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "X-CSRF-Token"}
    ok = client.options(f"{V1}/conversations", headers={"Origin": "http://localhost:5173", **preflight})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = client.options(f"{V1}/conversations", headers={"Origin": "https://evil.example", **preflight})
    assert "access-control-allow-origin" not in other.headers


def test_profile_name_required_surname_optional(env, caplog):
    client, _, _ = env
    sign_in(client, caplog)
    assert client.patch(f"{V1}/me", json={"name": "  "}).status_code == 400
    me = client.patch(f"{V1}/me", json={"name": " Хайрулло ", "surname": " "}).json()
    assert (me["name"], me["surname"]) == ("Хайрулло", None)
    me = client.patch(f"{V1}/me", json={"name": "Хайрулло", "surname": "Розиматов"}).json()
    assert client.get(f"{V1}/me").json()["surname"] == "Розиматов" == me["surname"]


def test_activity_keeps_the_session_alive(env, caplog):
    client, store, _ = env
    sign_in(client, caplog)
    (token_hash, (user_id, csrf, _)), = store.sessions.items()
    store.sessions[token_hash] = (user_id, csrf, datetime.now(UTC) + timedelta(days=3))
    r = client.get(f"{V1}/me")
    assert "Max-Age=" in r.headers["set-cookie"] and store.sessions[token_hash][2] > datetime.now(UTC) + timedelta(days=20)
    assert "set-cookie" not in client.get(f"{V1}/me").headers, "renewed at most once a day"


def _events(response) -> list[dict]:
    import json

    return [json.loads(line) for line in response.text.splitlines()]


def test_streamed_question_reports_stages_then_the_saved_exchange(env, caplog):
    client, store, _ = env
    sign_in(client, caplog, store=store)
    cid = client.post(f"{V1}/conversations").json()["id"]
    r = client.post(f"{V1}/conversations/{cid}/messages/stream", json={"question": "Вопрос"})
    assert r.headers["content-type"].startswith("application/x-ndjson")
    events = _events(r)
    assert [e["type"] for e in events] == ["stage", "stage", "done"] and events[0]["stage"] == "understand"
    assert events[-1]["exchange"]["answer"]["citations"][0]["id"] == "a/2"
    assert len(store.messages(cid)) == 2


def test_streamed_question_errors(env, caplog):
    client, store, rag = env
    sign_in(client, caplog)
    cid = client.post(f"{V1}/conversations").json()["id"]
    r = client.post(f"{V1}/conversations/{cid}/messages/stream", json={"question": "Вопрос"})
    assert (r.status_code, r.json()["code"]) == (400, "key_missing"), "checked before the stream starts"
    store.set_key(next(iter(store.users)), openrouter.encrypt(USER_KEY), "cdef")
    rag.reply = TimeoutError("slow")
    events = _events(client.post(f"{V1}/conversations/{cid}/messages/stream", json={"question": "Вопрос"}))
    assert events[-1] == {"type": "error", "status": 502, "error": {"code": "backend_error", "message": events[-1]["error"]["message"]}}


def test_stopped_question_ends_before_the_next_step_and_saves_nothing(env, caplog):
    import threading

    from app.api import chat

    client, store, rag = env
    sign_in(client, caplog, store=store)
    cid = client.post(f"{V1}/conversations").json()["id"]
    user = next(iter(store.users))
    cancelled = threading.Event()
    cancelled.set()  # hung up before the first step
    assert [line for line in chat.ask_stream(store, rag, user, cid, "Вопрос", cancelled)] == []
    assert rag.keys_seen == [], "the graph never got past its first step"

    reply, rag.reply = rag.reply, None
    stop = threading.Event()

    def hang_up_mid_run(question, conversation_id, on_stage=None, callbacks=None):
        on_stage("understand")
        stop.set()  # the model call in flight finishes, but its answer is dropped
        return reply

    rag.ask = hang_up_mid_run
    lines = list(chat.ask_stream(store, rag, user, cid, "Вопрос", stop))
    assert [line for line in lines if '"done"' in line or '"error"' in line] == []
    assert store.messages(cid) == []


def test_server_key_answers_within_the_daily_limit(env, caplog, monkeypatch):
    client, store, rag = env
    monkeypatch.setattr(chat, "SERVER_KEY", True)
    monkeypatch.setattr(chat, "DAILY_LIMIT_USD", 0.01)
    sign_in(client, caplog)  # no own key
    cid = client.post(f"{V1}/conversations").json()["id"]
    assert client.post(f"{V1}/conversations/{cid}/messages", json={"question": "Вопрос"}).status_code == 200
    assert rag.keys_seen == [None], "no user key set: the server key in .env pays"
    store.costs.append(0.01)  # today's server spend reaches the limit
    r = client.post(f"{V1}/conversations/{cid}/messages", json={"question": "Ещё"})
    assert (r.status_code, r.json()["code"]) == (429, "daily_limit")


def test_cost_meter_sums_openrouter_cost():
    from langchain_core.outputs import LLMResult

    from app.api.cost import CostMeter
    meter = CostMeter()
    for usage in ({"cost": 0.002}, {"cost": 0.0005}, {}):
        meter.on_llm_end(LLMResult(generations=[], llm_output={"token_usage": usage}))
    assert round(meter.total(), 6) == 0.0025 and meter.unpriced == 1
