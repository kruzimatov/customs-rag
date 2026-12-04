"""Settings for the web app API. The RAG pipeline's own settings stay in app/config.py."""
import os

import app.config  # noqa: F401  loads .env first

# Signs email codes; required. Generate one with: python -c "import secrets; print(secrets.token_urlsafe(32))"
APP_SECRET = os.environ["APP_SECRET"].encode()
APP_ENV = os.environ.get("APP_ENV", "production")  # dev allows MAIL_BACKEND=log and http cookies
SESSION_DAYS = int(os.environ.get("SESSION_DAYS", "30"))
COOKIE_SECURE = APP_ENV != "dev"  # browsers drop Secure cookies on http://localhost
CODE_TTL_MINUTES = int(os.environ.get("CODE_TTL_MINUTES", "10"))
CODE_MAX_TRIES = int(os.environ.get("CODE_MAX_TRIES", "5"))
CODE_RESEND_SECONDS = int(os.environ.get("CODE_RESEND_SECONDS", "60"))
MAIL_BACKEND = os.environ.get("MAIL_BACKEND", "log")  # log: the code goes to the server log (dev only)
# Encrypts stored OpenRouter keys; required. Generate: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
KEY_ENCRYPTION_KEY = os.environ["KEY_ENCRYPTION_KEY"].encode()
APP_URL = os.environ.get("APP_URL", "http://localhost:5173").rstrip("/")  # the web app's origin; /api is served under it
OPENROUTER_AUTH_URL = os.environ.get("OPENROUTER_AUTH_URL", "https://openrouter.ai/auth")
OPENROUTER_TIMEOUT = float(os.environ.get("OPENROUTER_TIMEOUT", "10"))
ASK_LIMIT = (int(os.environ.get("ASK_LIMIT_COUNT", "10")), int(os.environ.get("ASK_LIMIT_SECONDS", "60")))  # questions per user
AUTH_LIMIT = (int(os.environ.get("AUTH_LIMIT_COUNT", "20")), int(os.environ.get("AUTH_LIMIT_SECONDS", "600")))  # sign-in calls per IP
NEW_CHAT_TITLE = "Новый чат"
TITLE_CHARS = int(os.environ.get("TITLE_CHARS", "60"))  # a chat is named after its first question, cut to this length

if MAIL_BACKEND == "log" and APP_ENV != "dev":
    raise RuntimeError("MAIL_BACKEND=log prints sign-in codes to the log; allowed only with APP_ENV=dev")
