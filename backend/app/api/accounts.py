"""Email-code sign-in and sessions. Codes and session tokens are stored only as hashes."""
import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from app.api import mail
from app.api.errors import ApiError
from app.api.schemas import KeyStatus, Me
from app.api.settings import APP_SECRET, CODE_MAX_TRIES, CODE_RESEND_SECONDS, CODE_TTL_MINUTES, SERVER_KEY, SESSION_DAYS
from app.api.store import Store, User


def code_hash(email: str, code: str) -> str:
    return hmac.new(APP_SECRET, f"{email}:{code}".encode(), hashlib.sha256).hexdigest()


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start(store: Store, email: str) -> None:
    email, now = email.lower(), datetime.now(UTC)
    old = store.get_code(email)
    if old and now - old.sent_at < timedelta(seconds=CODE_RESEND_SECONDS):
        raise ApiError(429, "rate_limited", "Код уже отправлен, подождите минуту")
    code = f"{secrets.randbelow(10**6):06d}"
    store.save_code(email, code_hash(email, code), now + timedelta(minutes=CODE_TTL_MINUTES))
    mail.send_code(email, code)


def verify(store: Store, email: str, code: str) -> User:
    email = email.lower()
    saved = store.get_code(email)
    if saved is None:
        raise ApiError(400, "code_invalid", "Неверный код")
    if saved.expires_at <= datetime.now(UTC):
        store.delete_code(email)
        raise ApiError(400, "code_expired", "Код истёк, запросите новый")
    if not hmac.compare_digest(saved.code_hash, code_hash(email, code)):
        if saved.tries + 1 >= CODE_MAX_TRIES:
            store.delete_code(email)
        else:
            store.add_try(email)
        raise ApiError(400, "code_invalid", "Неверный код")
    store.delete_code(email)
    return store.user_by_email(email, str(uuid.uuid4()))


def open_session(store: Store, user: User) -> tuple[str, str]:
    """Returns (cookie token, CSRF token)."""
    if user.blocked:
        raise ApiError(403, "forbidden", "Аккаунт заблокирован администратором")
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    store.add_session(token_hash(token), user.id, csrf, datetime.now(UTC) + timedelta(days=SESSION_DAYS))
    return token, csrf


def me(user: User, csrf: str) -> Me:
    key = KeyStatus(connected=user.key_last4 is not None, last4=user.key_last4, server=SERVER_KEY)
    return Me(id=user.id, email=user.email, name=user.name, surname=user.surname, avatar_url=user.avatar_url, key=key, role=user.role,
              csrf_token=csrf)
