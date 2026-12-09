"""The front door: only the web app's proxy (Vercel) may call the API, and it alone names the client IP.

The proxy sends X-Proxy-Secret and X-Client-IP (the visitor address Vercel itself saw). Calls without
the secret are refused, so the public tunnel address cannot be used directly and nobody can fake an IP
to slip past the sign-in limits. /health stays open for uptime checks. Bodies over MAX_BODY are refused.
"""
import hmac
import json

OPEN_PATHS = {"/health"}


class GateMiddleware:
    def __init__(self, app, secret: str, max_body: int):
        self.app, self.secret, self.max_body = app, secret.encode(), max_body

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        if int(headers.get(b"content-length", b"0") or 0) > self.max_body:
            return await _refuse(send, 413, "too_long", "Слишком большой запрос")
        if self.secret and scope["path"] not in OPEN_PATHS:
            if not hmac.compare_digest(headers.get(b"x-proxy-secret", b""), self.secret):
                return await _refuse(send, 403, "backend_error", "Forbidden")
            ip = headers.get(b"x-client-ip", b"").decode() or "unknown"
            scope = {**scope, "client": (ip, 0)}
        await self.app(scope, receive, send)


async def _refuse(send, status: int, code: str, message: str) -> None:
    body = json.dumps({"code": code, "message": message}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})
