"""Google sign-in routes and the SMTP mail backend, offline: Google and the mail server are faked."""
import smtplib
from typing import ClassVar

import pytest
from fastapi.testclient import TestClient

from app.api import google, limits, mail
from app.api.deps import get_rag, get_store
from app.api.errors import ApiError
from app.main import app
from tests.fake_store import FakeStore

V1 = "/api/v1"
PROFILE = google.Profile(email="Ann@Gmail.com", email_verified=True, given_name="Анна", family_name="Ли",
                         picture="https://lh3.googleusercontent.com/a/x")


@pytest.fixture
def client(monkeypatch):
    store = FakeStore()
    app.dependency_overrides = {get_store: lambda: store, get_rag: lambda: None}
    limits.auth.hits.clear()
    monkeypatch.setattr(google, "enabled", True)
    yield TestClient(app), store
    app.dependency_overrides = {}


def _login(c) -> str:
    r = c.get(f"{V1}/auth/google/login", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"].startswith(google.AUTH_URL)
    return c.cookies["google_state"]


def test_google_round_trip_signs_in_and_fills_the_profile(client, monkeypatch):
    c, _ = client
    seen = {}
    monkeypatch.setattr(google, "profile", lambda code: seen.setdefault("code", code) and PROFILE)
    state = _login(c)
    r = c.get(f"{V1}/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"].endswith("/")
    assert seen["code"] == "abc"
    me = c.get(f"{V1}/me").json()
    assert (me["email"], me["name"], me["surname"], me["avatar_url"]) == ("ann@gmail.com", "Анна", "Ли", PROFILE.picture)


def test_google_keeps_a_name_the_user_already_chose(client, monkeypatch):
    c, store = client
    user = store.user_by_email("ann@gmail.com", "u1")
    store.set_profile(user.id, "Аня", None)
    monkeypatch.setattr(google, "profile", lambda code: PROFILE)
    c.get(f"{V1}/auth/google/callback?code=abc&state={_login(c)}", follow_redirects=False)
    assert c.get(f"{V1}/me").json()["name"] == "Аня"


@pytest.mark.parametrize("state", ["wrong", ""])
def test_google_callback_without_matching_state_is_refused(client, monkeypatch, state):
    c, _ = client
    monkeypatch.setattr(google, "profile", lambda code: PROFILE)
    _login(c)
    r = c.get(f"{V1}/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    assert r.headers["location"].endswith("/sign-in?error=google")
    assert c.get(f"{V1}/me").status_code == 401


def test_google_off_sends_back_to_sign_in(client, monkeypatch):
    c, _ = client
    monkeypatch.setattr(google, "enabled", False)
    r = c.get(f"{V1}/auth/google/login", follow_redirects=False)
    assert r.headers["location"].endswith("/sign-in?error=google_off")


class FakeSMTP:
    sent: ClassVar[list] = []
    fail = False

    def __init__(self, host, port, timeout):
        self.timeout = timeout

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        pass

    def login(self, user, password):
        if FakeSMTP.fail:
            raise smtplib.SMTPAuthenticationError(535, b"bad credentials")

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


def test_smtp_sends_the_code(monkeypatch):
    monkeypatch.setattr(mail, "MAIL_BACKEND", "smtp")
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    FakeSMTP.sent, FakeSMTP.fail = [], False
    mail.send_code("ann@gmail.com", "123456")
    msg = FakeSMTP.sent[0]
    assert msg["To"] == "ann@gmail.com" and "123456" in msg["Subject"]
    plain = msg.get_body(("plain",)).get_content()
    html = msg.get_body(("html",)).get_content()
    assert "123456" in plain.splitlines()  # the code alone on its own line
    assert ">123456</p>" in html


def test_smtp_failure_is_logged_and_reported(monkeypatch, caplog):
    monkeypatch.setattr(mail, "MAIL_BACKEND", "smtp")
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    FakeSMTP.fail = True
    with pytest.raises(ApiError) as e:
        mail.send_code("ann@gmail.com", "123456")
    assert e.value.status == 502 and "123456" not in caplog.text
