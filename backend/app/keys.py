"""Whose OpenRouter key pays for a request: the signed-in user's (set by the API around each question), else the env key (CLI, eval)."""
import os
from contextvars import ContextVar

from app import config

user_key: ContextVar[str | None] = ContextVar("user_key", default=None)


def openrouter(env_name: str) -> str | None:
    # a step on our own model server (e.g. LLM_API_KEY for gpu/llm.py) never gets the user's OpenRouter key
    if env_name != config.OPENROUTER_API_KEY_ENV:
        return os.environ.get(env_name)
    return user_key.get() or os.environ.get(env_name)
