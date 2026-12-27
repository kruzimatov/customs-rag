"""API v1 routes, mounted at /api/v1. Thin: each one calls the store or a service."""
import secrets
import threading
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse, StreamingResponse
from starlette.concurrency import iterate_in_threadpool

from app.api import accounts, chat, google, openrouter
from app.api.deps import COOKIE, RagDep, SessionDep, StoreDep, limit_ask, limit_auth, set_session_cookie
from app.api.errors import ApiError
from app.api.schemas import Ask, Conversation, ConversationRename, EmailStart, EmailVerify, Exchange, Feedback, KeyInput, KeyStatus, Me, Message, Profile
from app.api.settings import APP_URL, COOKIE_SECURE, NEW_CHAT_TITLE

router = APIRouter(prefix="/api/v1")
VERIFIER = "openrouter_verifier"
VERIFIER_PATH = "/api/v1/openrouter"
GOOGLE_STATE = "google_state"
GOOGLE_PATH = "/api/v1/auth/google"


def _not_found() -> ApiError:
    return ApiError(404, "not_found", "Чат не найден")


@router.post("/auth/email/start", status_code=204, dependencies=[Depends(limit_auth)])
def email_start(body: EmailStart, store: StoreDep) -> None:
    accounts.start(store, body.email)


@router.post("/auth/email/verify", dependencies=[Depends(limit_auth)])
def email_verify(body: EmailVerify, store: StoreDep, response: Response) -> Me:
    user = accounts.verify(store, body.email, body.code)
    token, csrf = accounts.open_session(store, user)
    set_session_cookie(response, token)
    return accounts.me(user, csrf)


@router.get("/auth/google/login", dependencies=[Depends(limit_auth)])
def google_login() -> RedirectResponse:
    if not google.enabled:
        return RedirectResponse(f"{APP_URL}/sign-in?error=google_off", status_code=302)
    state = secrets.token_urlsafe(32)
    response = RedirectResponse(google.login_url(state), status_code=302)
    response.set_cookie(GOOGLE_STATE, state, max_age=600, httponly=True, secure=COOKIE_SECURE, samesite="lax", path=GOOGLE_PATH)
    return response


@router.get("/auth/google/callback", include_in_schema=False)
def google_callback(request: Request, store: StoreDep, code: str = "", state: str = "") -> RedirectResponse:
    """Google sends the user back here; the state cookie proves this browser started the sign-in."""
    saved = request.cookies.get(GOOGLE_STATE)
    found = google.profile(code) if code and saved and secrets.compare_digest(saved, state) else None
    user = store.user_by_email(found.email.lower(), str(uuid.uuid4())) if found else None
    if found is None or user.blocked:
        response = RedirectResponse(f"{APP_URL}/sign-in?error=google", status_code=302)
    else:
        if not user.name and found.given_name:
            store.set_profile(user.id, found.given_name[:80], (found.family_name or "")[:80] or None)
        if found.picture != user.avatar_url:
            store.set_avatar(user.id, found.picture)
        token, _ = accounts.open_session(store, user)
        response = RedirectResponse(f"{APP_URL}/", status_code=302)
        set_session_cookie(response, token)
    response.delete_cookie(GOOGLE_STATE, path=GOOGLE_PATH)
    return response


@router.post("/auth/logout", status_code=204)
def logout(session: SessionDep, store: StoreDep, response: Response) -> None:
    store.delete_session(session.token_hash)
    response.delete_cookie(COOKIE, path="/api")


@router.get("/me")
def get_me(session: SessionDep) -> Me:
    return accounts.me(session.user, session.csrf)


@router.patch("/me")
def update_me(body: Profile, session: SessionDep, store: StoreDep) -> Me:
    name, surname = body.name.strip(), (body.surname or "").strip() or None
    if not name:
        raise ApiError(400, "backend_error", "Укажите имя")
    store.set_profile(session.user.id, name, surname)
    return accounts.me(session.user.model_copy(update={"name": name, "surname": surname}), session.csrf)


@router.delete("/me", status_code=204)
def delete_me(session: SessionDep, store: StoreDep, rag: RagDep, response: Response) -> None:
    for c in store.conversations(session.user.id):
        rag.forget(c.id)
    store.delete_user(session.user.id)
    response.delete_cookie(COOKIE, path="/api")


@router.put("/openrouter/key")
def save_key(body: KeyInput, session: SessionDep, store: StoreDep) -> KeyStatus:
    key = body.key.strip()
    openrouter.check(key)
    store.set_key(session.user.id, openrouter.encrypt(key), key[-4:])
    return KeyStatus(connected=True, last4=key[-4:])


@router.delete("/openrouter/key", status_code=204)
def delete_key(session: SessionDep, store: StoreDep) -> None:
    store.set_key(session.user.id, None, None)


@router.get("/openrouter/connect")
def connect(session: SessionDep) -> RedirectResponse:
    verifier, url = openrouter.pkce()
    response = RedirectResponse(url, status_code=302)
    response.set_cookie(VERIFIER, verifier, max_age=600, httponly=True, secure=COOKIE_SECURE, samesite="lax", path=VERIFIER_PATH)
    return response


@router.get("/openrouter/callback", include_in_schema=False)
def callback(request: Request, session: SessionDep, store: StoreDep, code: str = "") -> RedirectResponse:
    """OpenRouter sends the user back here; the verifier cookie proves this browser started the connect."""
    verifier = request.cookies.get(VERIFIER)
    key = openrouter.exchange(code, verifier) if code and verifier else None
    if key:
        store.set_key(session.user.id, openrouter.encrypt(key), key[-4:])
    response = RedirectResponse(f"{APP_URL}/" if key else f"{APP_URL}/connect?error=openrouter", status_code=302)
    response.delete_cookie(VERIFIER, path=VERIFIER_PATH)
    return response


@router.get("/conversations")
def list_conversations(session: SessionDep, store: StoreDep) -> list[Conversation]:
    return store.conversations(session.user.id)


@router.post("/conversations", status_code=201)
def create_conversation(session: SessionDep, store: StoreDep) -> Conversation:
    return store.add_conversation(session.user.id, str(uuid.uuid4()), NEW_CHAT_TITLE)


@router.patch("/conversations/{conversation_id}")
def rename_conversation(conversation_id: str, body: ConversationRename, session: SessionDep, store: StoreDep) -> Conversation:
    renamed = store.rename(session.user.id, conversation_id, body.title.strip() or NEW_CHAT_TITLE)
    if renamed is None:
        raise _not_found()
    return renamed


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, session: SessionDep, store: StoreDep, rag: RagDep) -> None:
    if store.conversation(session.user.id, conversation_id) is None:
        raise _not_found()
    rag.forget(conversation_id)
    store.delete_conversation(session.user.id, conversation_id)


@router.get("/conversations/{conversation_id}/messages")
def list_messages(conversation_id: str, session: SessionDep, store: StoreDep) -> list[Message]:
    if store.conversation(session.user.id, conversation_id) is None:
        raise _not_found()
    return store.messages(conversation_id)


@router.post("/conversations/{conversation_id}/messages", dependencies=[Depends(limit_ask)])
def ask(conversation_id: str, body: Ask, session: SessionDep, store: StoreDep, rag: RagDep) -> Exchange:
    return chat.ask(store, rag, session.user.id, conversation_id, body.question)


@router.post("/conversations/{conversation_id}/messages/stream", dependencies=[Depends(limit_ask)],
             response_class=StreamingResponse)
def ask_stream(conversation_id: str, body: Ask, session: SessionDep, store: StoreDep, rag: RagDep) -> StreamingResponse:
    """Same as POST /messages, with progress: one JSON object per line (application/x-ndjson)."""
    cancelled = threading.Event()
    lines = chat.ask_stream(store, rag, session.user.id, conversation_id, body.question, cancelled)

    async def until_hangup() -> AsyncIterator[str]:
        try:
            async for line in iterate_in_threadpool(lines):
                yield line
        finally:  # the client hung up (stop button) or the answer is done: either way no further steps
            cancelled.set()

    return StreamingResponse(until_hangup(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})  # no proxy buffering


@router.put("/messages/{message_id}/feedback", status_code=204)
def feedback(message_id: str, body: Feedback, session: SessionDep, store: StoreDep) -> None:
    if not store.set_feedback(session.user.id, message_id, body.rating, body.comment):
        raise ApiError(404, "not_found", "Сообщение не найдено")
