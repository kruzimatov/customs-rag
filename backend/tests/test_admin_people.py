"""Admin console API: users (role, blocking), overview, audit log."""
from fastapi.testclient import TestClient

from app.api import accounts
from app.main import app
from tests.test_admin import ADMIN, _add, _admin, env  # noqa: F401  (env is the shared fixture)
from tests.test_api import _code


def _other(store):
    """A second, signed-in user with its own client."""
    user = store.user_by_email("second@example.com", "user-2")
    token, _ = accounts.open_session(store, user)
    return TestClient(app, cookies={"session": token}), user.model_dump()


def test_admin_changes_a_role_and_it_is_logged(env, caplog):
    client, store, _ = env
    _admin(client, caplog, store)
    _, user = _other(store)
    assert {u["email"] for u in client.get(f"{ADMIN}/users").json()} >= {"second@example.com"}
    r = client.patch(f"{ADMIN}/users/{user['id']}", json={"role": "admin"})
    assert r.status_code == 200, r.json()
    assert r.json()["role"] == "admin"
    log = client.get(f"{ADMIN}/audit").json()
    assert (log[0]["action"], log[0]["target"], log[0]["detail"]) == ("role_changed", "second@example.com", "user → admin")


def test_blocking_ends_sessions_and_sign_in(env, caplog):
    client, store, _ = env
    _admin(client, caplog, store)
    other, user = _other(store)
    assert client.patch(f"{ADMIN}/users/{user['id']}", json={"blocked": True}).json()["blocked"] is True
    assert other.get("/api/v1/me").status_code == 401
    assert other.post("/api/v1/auth/email/start", json={"email": "second@example.com"}).status_code == 204

    r = other.post("/api/v1/auth/email/verify", json={"email": "second@example.com", "code": _code(caplog)})
    assert (r.status_code, r.json()["code"]) == (403, "forbidden")


def test_admin_cannot_change_own_account(env, caplog):
    client, store, _ = env
    me = _admin(client, caplog, store)
    r = client.patch(f"{ADMIN}/users/{me['id']}", json={"role": "user"})
    assert (r.status_code, r.json()["code"]) == (403, "forbidden")


def test_overview_and_draft_in_audit(env, caplog, monkeypatch):
    client, store, _ = env
    _admin(client, caplog, store)
    _add(client, monkeypatch, "a")
    o = client.get(f"{ADMIN}/overview?days=30").json()
    assert (o["days"], o["documents"]) == (30, 1)
    assert client.get(f"{ADMIN}/audit").json()[0]["action"] == "draft_added"
