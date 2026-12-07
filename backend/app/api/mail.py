"""Sends sign-in codes: MAIL_BACKEND=log writes them to the server log (dev only), smtp sends a real email."""
import logging
import smtplib
from email.message import EmailMessage

from app.api.errors import ApiError
from app.api.settings import CODE_TTL_MINUTES, MAIL_BACKEND, MAIL_FROM, SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_TIMEOUT, SMTP_USER

log = logging.getLogger(__name__)


def _message(email: str, code: str) -> EmailMessage:
    """Plain text plus matching HTML, the code alone on its own line: the shape Gmail's "Copy code" card looks for."""
    msg = EmailMessage()
    msg["Subject"] = f"Код подтверждения: {code}"
    msg["From"] = f"Customs Chatbot Assistant <{MAIL_FROM}>"
    msg["To"] = email
    note = f"Код действует {CODE_TTL_MINUTES} минут. Если вы не запрашивали вход, просто проигнорируйте это письмо."
    msg.set_content(f"Ваш код подтверждения:\n\n{code}\n\n{note}\n")
    msg.add_alternative(
        '<div style="font-family:Arial,sans-serif;color:#111;max-width:480px">'
        "<p>Ваш код подтверждения:</p>"
        f'<p style="font-size:32px;font-weight:bold;letter-spacing:6px;margin:16px 0">{code}</p>'
        f'<p style="color:#666;font-size:14px">{note}</p></div>',
        subtype="html",
    )
    return msg


def send_code(email: str, code: str) -> None:
    if MAIL_BACKEND == "log":
        log.warning("sign-in code for %s: %s (MAIL_BACKEND=log, dev only)", email, code)
        return
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=SMTP_TIMEOUT) as smtp:
            smtp.starttls()
            smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.send_message(_message(email, code))
    except (smtplib.SMTPException, OSError) as e:
        log.error("sign-in email to %s failed: %s", email, e)
        raise ApiError(502, "backend_error", "Не удалось отправить письмо, попробуйте позже") from None
