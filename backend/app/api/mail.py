"""Sends sign-in codes. Only the dev backend exists so far: the code goes to the server log."""
import logging

from app.api.settings import MAIL_BACKEND

log = logging.getLogger(__name__)


def send_code(email: str, code: str) -> None:
    if MAIL_BACKEND != "log":
        raise RuntimeError(f"mail backend {MAIL_BACKEND!r} is not built yet")
    log.warning("sign-in code for %s: %s (MAIL_BACKEND=log, dev only)", email, code)
