"""Whose OpenRouter key pays for a request: the signed-in user's (set by the API around each question), else the env key (CLI, eval)."""
import os
from contextvars import ContextVar

user_key: ContextVar[str | None] = ContextVar("user_key", default=None)


def openrouter(env_name: str) -> str | None:
    return user_key.get() or os.environ.get(env_name)
