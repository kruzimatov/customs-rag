"""Sealed requests: the tunnel and proxy between the browser and this server see only ciphertext.

The web app makes a fresh AES-256-GCM key for every request, wraps it with this server's RSA-OAEP
public key (pinned in the web app build, so the tunnel cannot swap it) and sends it in X-Seal-Key.
A body travels as base64(iv || ciphertext), bound to "METHOD path" (and " response" on the way back),
so a sealed body replayed on another route does not open. NDJSON responses are sealed line by line.
Requests without X-Seal-Key pass through unchanged (tests, curl, dev).
"""
import base64
import binascii
import json
import logging
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

log = logging.getLogger(__name__)

HEADER = b"x-seal-key"
OAEP = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
IV = 12


def seal(key: bytes, data: bytes, aad: bytes) -> bytes:
    iv = os.urandom(IV)
    return base64.b64encode(iv + AESGCM(key).encrypt(iv, data, aad))


def unseal(key: bytes, token: bytes, aad: bytes) -> bytes:
    raw = base64.b64decode(token, validate=True)
    return AESGCM(key).decrypt(raw[:IV], raw[IV:], aad)


def load_private_key(b64_pem: str) -> rsa.RSAPrivateKey | None:
    """SEAL_PRIVATE_KEY is the PEM private key, base64-encoded to fit one .env line. Empty: sealing off."""
    if not b64_pem:
        return None
    key = serialization.load_pem_private_key(base64.b64decode(b64_pem), password=None)
    if not isinstance(key, rsa.RSAPrivateKey):
        raise RuntimeError("SEAL_PRIVATE_KEY must be an RSA private key")
    return key


class SealMiddleware:
    """Pure ASGI, so streamed answers are sealed as they go instead of being buffered."""

    def __init__(self, app, private_key: rsa.RSAPrivateKey | None):
        self.app, self.private_key = app, private_key

    async def __call__(self, scope, receive, send):
        wrapped = dict(scope.get("headers", [])).get(HEADER) if scope["type"] == "http" else None
        if wrapped is None:
            return await self.app(scope, receive, send)
        if self.private_key is None:
            return await _reject(send, "sealing is not configured on the server")
        aad = f"{scope['method']} {scope['path']}".encode()
        try:
            key = self.private_key.decrypt(base64.b64decode(wrapped, validate=True), OAEP)
            body = await _read(receive)
            plain = unseal(key, body, aad) if body else b""
        except (ValueError, binascii.Error, InvalidTag):
            log.warning("sealed request did not open: %s %s", scope["method"], scope["path"])
            return await _reject(send, "sealed request did not open")
        headers = [(k, v) for k, v in scope["headers"] if k != b"content-length"]
        scope = {**scope, "headers": [*headers, (b"content-length", str(len(plain)).encode())]}
        await self.app(scope, _replay(plain, receive), _Sealer(send, key, aad + b" response"))


class _Sealer:
    """Wraps `send`: plain JSON is sealed whole at the end, NDJSON one line at a time."""

    def __init__(self, send, key: bytes, aad: bytes):
        self.send, self.key, self.aad = send, key, aad
        self.start: dict | None = None
        self.stream = False
        self.buffer = b""

    async def __call__(self, message):
        if message["type"] == "http.response.start":
            headers = [(k, v) for k, v in message["headers"] if k != b"content-length"]
            self.stream = any(k == b"content-type" and v.startswith(b"application/x-ndjson") for k, v in headers)
            self.start = {**message, "headers": [*headers, (b"x-sealed", b"1")]}
            if self.stream:
                await self.send(self.start)
            return
        if message["type"] != "http.response.body":
            return await self.send(message)
        self.buffer += message.get("body", b"")
        more = message.get("more_body", False)
        if self.stream:
            *lines, self.buffer = self.buffer.split(b"\n")
            if not more and self.buffer:
                lines, self.buffer = [*lines, self.buffer], b""
            out = b"".join(seal(self.key, line, self.aad) + b"\n" for line in lines if line.strip())
            return await self.send({"type": "http.response.body", "body": out, "more_body": more})
        if more:
            return
        out = seal(self.key, self.buffer, self.aad) if self.buffer else b""
        start = {**self.start, "headers": [*self.start["headers"], (b"content-length", str(len(out)).encode())]}
        await self.send(start)
        await self.send({"type": "http.response.body", "body": out})


async def _read(receive) -> bytes:
    body, more = b"", True
    while more:
        message = await receive()
        body += message.get("body", b"")
        more = message.get("more_body", False)
    return body


def _replay(body: bytes, receive):
    """The opened body once, then the real channel, so a streamed answer still hears the client disconnect."""
    sent = False

    async def replay():
        nonlocal sent
        if sent:
            return await receive()
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}

    return replay


async def _reject(send, message: str) -> None:
    body = json.dumps({"code": "backend_error", "message": message}).encode()
    await send({"type": "http.response.start", "status": 400,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})
