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
MAIL_BACKEND = os.environ.get("MAIL_BACKEND", "log")  # log: code to the server log (dev only); smtp: real email
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))  # STARTTLS
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")  # Gmail: an app password, not the account password
MAIL_FROM = os.environ.get("MAIL_FROM", "") or SMTP_USER
SMTP_TIMEOUT = float(os.environ.get("SMTP_TIMEOUT", "15"))
# Google sign-in; both empty turns it off. Redirect URI to register: {APP_URL}/api/v1/auth/google/callback
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GOOGLE_TIMEOUT = float(os.environ.get("GOOGLE_TIMEOUT", "10"))
# Encrypts stored OpenRouter keys; required. Generate: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
KEY_ENCRYPTION_KEY = os.environ["KEY_ENCRYPTION_KEY"].encode()
# Opens sealed requests (app/api/seal.py); empty turns sealing off. The matching public key goes to the web app's
# VITE_SEAL_PUBLIC_KEY. Generate both: python -m app.api.seal_keys
SEAL_PRIVATE_KEY = os.environ.get("SEAL_PRIVATE_KEY", "")
# Shared with the web app's proxy (Vercel env PROXY_SECRET); set: every call but /health must carry it. Empty: open (dev).
PROXY_SECRET = os.environ.get("PROXY_SECRET", "")
MAX_BODY_BYTES = int(os.environ.get("MAX_BODY_BYTES", "65536"))
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_BYTES", str(8 * 1024 * 1024)))  # admin routes: Word uploads
APP_URL = os.environ.get("APP_URL", "http://localhost:5173").rstrip("/")  # the web app's origin; /api is served under it
OPENROUTER_AUTH_URL = os.environ.get("OPENROUTER_AUTH_URL", "https://openrouter.ai/auth")
OPENROUTER_TIMEOUT = float(os.environ.get("OPENROUTER_TIMEOUT", "10"))
ASK_LIMIT = (int(os.environ.get("ASK_LIMIT_COUNT", "10")), int(os.environ.get("ASK_LIMIT_SECONDS", "60")))  # questions per user
AUTH_LIMIT = (int(os.environ.get("AUTH_LIMIT_COUNT", "20")), int(os.environ.get("AUTH_LIMIT_SECONDS", "600")))  # sign-in calls per IP
# Users without their own OpenRouter key ask on the server key (OPENROUTER_API_KEY) until today's cost reaches this.
# 0 turns the server key off for questions: every user must connect a key. Also set a credit limit on the key itself.
DAILY_LIMIT_USD = float(os.environ.get("DAILY_LIMIT_USD", "0"))
SERVER_KEY = DAILY_LIMIT_USD > 0
DAY_TIMEZONE = os.environ.get("DAY_TIMEZONE", "Asia/Tashkent")  # where a day starts for usage and the daily limit
NEW_CHAT_TITLE = "Новый чат"
TITLE_CHARS = int(os.environ.get("TITLE_CHARS", "60"))
SLOW_SECONDS = int(os.environ.get("SLOW_SECONDS", "30"))  # question log: answers slower than this are "slow"  # a chat is named after its first question, cut to this length

if MAIL_BACKEND not in ("log", "smtp"):
    raise RuntimeError(f"MAIL_BACKEND must be log or smtp, not {MAIL_BACKEND!r}")
if MAIL_BACKEND == "log" and APP_ENV != "dev":
    raise RuntimeError("MAIL_BACKEND=log prints sign-in codes to the log; allowed only with APP_ENV=dev")
if MAIL_BACKEND == "smtp" and not (SMTP_USER and SMTP_PASSWORD):
    raise RuntimeError("MAIL_BACKEND=smtp needs SMTP_USER and SMTP_PASSWORD")
if bool(GOOGLE_CLIENT_ID) != bool(GOOGLE_CLIENT_SECRET):
    raise RuntimeError("set both GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET, or neither")
if SERVER_KEY and not os.environ.get(app.config.OPENROUTER_API_KEY_ENV):
    raise RuntimeError(f"DAILY_LIMIT_USD is set but {app.config.OPENROUTER_API_KEY_ENV} is empty: there is no server key")
if APP_ENV != "dev" and not PROXY_SECRET:
    raise RuntimeError("PROXY_SECRET is required outside dev: without it anyone can call the API directly")
