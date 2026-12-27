"""Admin API against FakeStore and FakeAdminStore: role check, add by link, preview diff, publish job, rollback."""
import time

import pytest
from fastapi.testclient import TestClient

from app.api import limits
from app.api.deps import get_admin_store, get_store
from app.main import app
from ingest import lex_fetch
from tests.fake_admin_store import FakeAdminStore
from tests.fake_store import FakeStore
from tests.test_api import sign_in

ADMIN = "/api/v1/admin"
DOC = "# Act {v}\n- **Lex ID:** 7\n- **Status:** Действующий\n1. Первый пункт.\n2. Второй пункт {v}.\n"


@pytest.fixture
def env():
    store, admin = FakeStore(), FakeAdminStore({"7": {"lex-7/main/p-1": ("Act > п. 1", "1. Первый пункт."),
                                                      "lex-7/main/p-9": ("Act > п. 9", "9. Old.")}})
    admin.people = store
    app.dependency_overrides = {get_store: lambda: store, get_admin_store: lambda: admin}
    limits.auth.hits.clear()
    yield TestClient(app), store, admin
    app.dependency_overrides = {}


def _admin(client, caplog, store):
    me = sign_in(client, caplog).json()
    store.users[me["id"]] = store.users[me["id"]].model_copy(update={"role": "admin"})
    return me


def _wait(client, job_id):
    for _ in range(100):
        job = client.get(f"{ADMIN}/jobs/{job_id}").json()
        if job["state"] in ("done", "failed"):
            return job
        time.sleep(0.01)
    raise AssertionError("job did not finish")


def _add(client, monkeypatch, v):
    monkeypatch.setattr(lex_fetch, "fetch", lambda url: ("7", DOC.format(v=v)))
    r = client.post(f"{ADMIN}/documents", json={"url": "https://lex.uz/docs/7"})
    assert r.status_code == 201
    return r.json()


def test_admin_routes_need_an_admin(env, caplog):
    client, _, _ = env
    assert client.get(f"{ADMIN}/documents").status_code == 401
    me = sign_in(client, caplog).json()
    assert me["role"] == "user"
    r = client.get(f"{ADMIN}/documents")
    assert (r.status_code, r.json()["code"]) == (403, "forbidden")


def test_preview_shows_changes_against_the_live_act(env, caplog, monkeypatch):
    client, store, _ = env
    _admin(client, caplog, store)
    draft = _add(client, monkeypatch, "a")
    assert (draft["version"], draft["status"], draft["source"]) == (1, "draft", "lex_url")
    p = client.get(f"{ADMIN}/versions/{draft['id']}/preview").json()
    changes = {c["id"]: c["change"] for c in p["chunks"]}
    assert changes["lex-7/main/p-2"] == "added" and p["removed"] == ["lex-7/main/p-9"]
    assert changes["lex-7/main/p-1"] in ("same", "changed")


def test_publish_then_rollback(env, caplog, monkeypatch):
    client, store, admin = env
    _admin(client, caplog, store)
    v1, v2 = _add(client, monkeypatch, "a"), _add(client, monkeypatch, "b")
    for v in (v1, v2):
        r = client.post(f"{ADMIN}/versions/{v['id']}/publish")
        assert r.status_code == 202 and _wait(client, r.json()["id"])["state"] == "done"
    assert "Второй пункт b." in admin.live["7"]["lex-7/main/p-2"][1]
    job = client.post(f"{ADMIN}/versions/{v1['id']}/publish").json()  # rollback = publish the older version
    assert _wait(client, job["id"])["state"] == "done"
    assert "Второй пункт a." in admin.live["7"]["lex-7/main/p-2"][1]
    statuses = {v["version"]: v["status"] for v in client.get(f"{ADMIN}/documents/7").json()["versions"]}
    assert statuses == {1: "published", 2: "superseded"}


def test_failed_publish_is_visible_and_can_be_retried(env, caplog, monkeypatch):
    client, store, admin = env
    _admin(client, caplog, store)
    v = _add(client, monkeypatch, "a")
    admin.publish_error = TimeoutError("embedding call timed out")
    job = _wait(client, client.post(f"{ADMIN}/versions/{v['id']}/publish").json()["id"])
    assert job["state"] == "failed" and "timed out" in job["error"]
    admin.publish_error = None
    retried = client.post(f"{ADMIN}/jobs/{job['id']}/retry").json()
    assert _wait(client, retried["id"])["state"] == "done"
    assert client.post(f"{ADMIN}/jobs/{retried['id']}/retry").status_code == 400


def test_bad_link_is_a_clear_error(env, caplog):
    client, store, _ = env
    _admin(client, caplog, store)
    r = client.post(f"{ADMIN}/documents", json={"url": "https://example.com/docs/1"})
    assert (r.status_code, r.json()["code"]) == (400, "invalid_document")


def test_hide_from_search(env, caplog):
    client, store, admin = env
    _admin(client, caplog, store)
    r = client.patch(f"{ADMIN}/documents/7/searchable", json={"searchable": False})
    assert r.status_code == 200 and r.json()["searchable"] is False and "7" in admin.hidden


def test_word_upload_creates_a_docx_draft(env, caplog, monkeypatch):
    import base64

    from ingest import docx
    client, store, _ = env
    _admin(client, caplog, store)
    monkeypatch.setattr(docx, "to_markdown", lambda data, lex_id: DOC.format(v="w") if data == b"word" else "")
    body = {"lex_id": "7", "filename": "act.docx", "content_base64": base64.b64encode(b"word").decode()}
    r = client.post(f"{ADMIN}/documents/upload", json=body)
    assert r.status_code == 201 and r.json()["source"] == "docx"
    bad = client.post(f"{ADMIN}/documents/upload", json={**body, "content_base64": "@@@@"})
    assert (bad.status_code, bad.json()["code"]) == (400, "invalid_document")
