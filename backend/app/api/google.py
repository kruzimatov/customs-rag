"""Google sign-in (OAuth 2.0 authorization code flow). Off when GOOGLE_CLIENT_ID is empty."""
import logging
from urllib.parse import urlencode

import httpx
from pydantic import BaseModel, ValidationError

from app.api.settings import APP_URL, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_TIMEOUT

log = logging.getLogger(__name__)
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
CALLBACK_URL = f"{APP_URL}/api/v1/auth/google/callback"
enabled = bool(GOOGLE_CLIENT_ID)


class Profile(BaseModel):
    email: str
    email_verified: bool = False
    given_name: str | None = None
    family_name: str | None = None
    picture: str | None = None


def login_url(state: str) -> str:
    query = urlencode({"client_id": GOOGLE_CLIENT_ID, "redirect_uri": CALLBACK_URL, "response_type": "code",
                       "scope": "openid email profile", "state": state, "prompt": "select_account"})
    return f"{AUTH_URL}?{query}"


def profile(code: str) -> Profile | None:
    """The signed-in Google account, or None (logged) if Google refused or the email is not verified."""
    try:
        token = httpx.post(TOKEN_URL, timeout=GOOGLE_TIMEOUT, data={
            "code": code, "client_id": GOOGLE_CLIENT_ID, "client_secret": GOOGLE_CLIENT_SECRET,
            "redirect_uri": CALLBACK_URL, "grant_type": "authorization_code"})
        token.raise_for_status()
        info = httpx.get(USERINFO_URL, timeout=GOOGLE_TIMEOUT,
                         headers={"Authorization": f"Bearer {token.json()['access_token']}"})
        info.raise_for_status()
        found = Profile.model_validate(info.json())
    except (httpx.HTTPError, KeyError, ValueError, ValidationError) as e:
        log.warning("Google sign-in failed: %s", e)
        return None
    if not found.email_verified:
        log.warning("Google sign-in refused: email %s is not verified", found.email)
        return None
    return found
