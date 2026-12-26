"""Request dependencies: the store, the graph, and the signed-in user with the CSRF check on writes."""
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request, Response

from app.api import limits
from app.api.accounts import token_hash
from app.api.admin_store import AdminStore
from app.api.chat import Rag
from app.api.errors import ApiError
from app.api.settings import COOKIE_SECURE, SESSION_DAYS
from app.api.store import Store, User
from app.db import pool

COOKIE = "session"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
_store = Store(pool)
_admin_store = AdminStore(pool)


def get_store() -> Store:
    return _store


def get_rag(request: Request) -> Rag:
    return Rag(request.app.state.graph)


@dataclass
class Session:
    user: User
    csrf: str
    token_hash: str


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True, secure=COOKIE_SECURE,
                        samesite="lax", path="/api")


def current_session(request: Request, response: Response, store: Annotated[Store, Depends(get_store)]) -> Session:
    """The signed-in user. Activity keeps a session alive: at most once a day it is pushed SESSION_DAYS ahead."""
    token = request.cookies.get(COOKIE)
    found = store.session(token_hash(token)) if token else None
    if found is None:
        raise ApiError(401, "unauthenticated", "Войдите в систему")
    user, csrf, expires_at = found
    renewed = datetime.now(UTC) + timedelta(days=SESSION_DAYS)
    if renewed - expires_at > timedelta(days=1):
        store.extend_session(token_hash(token), renewed)
        set_session_cookie(response, token)
    if request.method not in SAFE_METHODS and not hmac.compare_digest(request.headers.get("X-CSRF-Token", ""), csrf):
        raise ApiError(403, "csrf_failed", "Обновите страницу и повторите")
    return Session(user, csrf, token_hash(token))


def limit_auth(request: Request) -> None:
    limits.auth.hit(request.client.host if request.client else "unknown")


def limit_ask(session: Annotated[Session, Depends(current_session)]) -> None:
    limits.ask.hit(session.user.id)


def admin_session(session: Annotated[Session, Depends(current_session)]) -> Session:
    """The signed-in user, only if an admin; the server check behind every /admin route."""
    if session.user.role != "admin":
        raise ApiError(403, "forbidden", "Доступ только для администратора")
    return session


def get_admin_store() -> AdminStore:
    return _admin_store


StoreDep = Annotated[Store, Depends(get_store)]
RagDep = Annotated[Rag, Depends(get_rag)]
SessionDep = Annotated[Session, Depends(current_session)]
AdminDep = Annotated[Session, Depends(admin_session)]
AdminStoreDep = Annotated[AdminStore, Depends(get_admin_store)]
