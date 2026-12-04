"""The user's own OpenRouter key: checked with OpenRouter, stored encrypted, or obtained by OAuth PKCE."""
import base64
import hashlib
import logging
import secrets
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken

from app import config
from app.api.errors import ApiError
from app.api.settings import APP_URL, KEY_ENCRYPTION_KEY, OPENROUTER_AUTH_URL, OPENROUTER_TIMEOUT

log = logging.getLogger(__name__)
_fernet = Fernet(KEY_ENCRYPTION_KEY)
CALLBACK_URL = f"{APP_URL}/api/v1/openrouter/callback"


def encrypt(key: str) -> bytes:
    return _fernet.encrypt(key.encode())


def decrypt(token: bytes) -> str:
    try:
        return _fernet.decrypt(token).decode()
    except InvalidToken:
        log.error("a stored OpenRouter key does not decrypt; was KEY_ENCRYPTION_KEY changed?")
        raise ApiError(400, "key_invalid", "Подключите ключ OpenRouter заново") from None


def check(key: str) -> None:
    """Raises key_invalid unless OpenRouter accepts the key. Reads key info only, costs nothing."""
    try:
        r = httpx.get(f"{config.OPENROUTER_BASE_URL}/key", headers={"Authorization": f"Bearer {key}"}, timeout=OPENROUTER_TIMEOUT)
    except httpx.HTTPError as e:
        log.warning("OpenRouter key check failed: %s", e)
        raise ApiError(502, "backend_error", "OpenRouter не отвечает, попробуйте позже") from None
    if r.status_code in (401, 403):
        raise ApiError(400, "key_invalid", "OpenRouter не принял этот ключ")
    if r.status_code != 200:
        log.warning("OpenRouter key check answered %s", r.status_code)
        raise ApiError(502, "backend_error", "OpenRouter не отвечает, попробуйте позже")


def pkce() -> tuple[str, str]:
    """(verifier kept in a cookie, URL to send the user to)."""
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    query = urlencode({"callback_url": CALLBACK_URL, "code_challenge": challenge, "code_challenge_method": "S256"})
    return verifier, f"{OPENROUTER_AUTH_URL}?{query}"


def exchange(code: str, verifier: str) -> str | None:
    """The key OpenRouter made for this sign-in, or None (logged) if the exchange failed."""
    try:
        r = httpx.post(f"{config.OPENROUTER_BASE_URL}/auth/keys", timeout=OPENROUTER_TIMEOUT,
                       json={"code": code, "code_verifier": verifier, "code_challenge_method": "S256"})
        r.raise_for_status()
        return r.json()["key"]
    except (httpx.HTTPError, KeyError, ValueError) as e:
        log.warning("OpenRouter code exchange failed: %s", e)
        return None
