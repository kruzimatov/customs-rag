"""Sealed requests round trip through SealMiddleware: JSON, NDJSON stream, empty body, tampering, replay on another route."""
import base64
import json
import os

from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from app.api.seal import OAEP, SealMiddleware, seal, unseal

PRIVATE = rsa.generate_private_key(public_exponent=65537, key_size=2048)

app = FastAPI()
app.add_middleware(SealMiddleware, private_key=PRIVATE)


@app.post("/echo")
async def echo(request: Request):
    return {"got": await request.json()}


@app.post("/other")
async def other(request: Request):
    return {"got": await request.json()}


@app.get("/stream")
def stream():
    return StreamingResponse((json.dumps({"n": n}) + "\n" for n in range(3)), media_type="application/x-ndjson")


@app.delete("/gone", status_code=204)
def gone():
    return None


client = TestClient(app)


def sealed(method: str, path: str, body: dict | None = None):
    key = os.urandom(32)
    headers = {"X-Seal-Key": base64.b64encode(PRIVATE.public_key().encrypt(key, OAEP)).decode()}
    content = seal(key, json.dumps(body).encode(), f"{method} {path}".encode()) if body is not None else None
    if content is not None:
        headers["Content-Type"] = "application/json"
    return key, client.request(method, path, content=content, headers=headers)


def opened(key: bytes, method: str, path: str, token: bytes) -> bytes:
    return unseal(key, token, f"{method} {path} response".encode())


def test_json_round_trip_and_wire_is_ciphertext():
    key, r = sealed("POST", "/echo", {"key": "sk-or-secret"})
    assert r.status_code == 200 and r.headers["x-sealed"] == "1"
    assert b"sk-or-secret" not in r.content
    assert json.loads(opened(key, "POST", "/echo", r.content)) == {"got": {"key": "sk-or-secret"}}


def test_stream_is_sealed_line_by_line():
    key, r = sealed("GET", "/stream")
    lines = [line for line in r.content.split(b"\n") if line]
    assert [json.loads(opened(key, "GET", "/stream", line)) for line in lines] == [{"n": 0}, {"n": 1}, {"n": 2}]


def test_empty_response_stays_empty():
    _, r = sealed("DELETE", "/gone")
    assert r.status_code == 204 and r.content == b""


def test_tampered_or_replayed_body_is_rejected():
    key = os.urandom(32)
    wrapped = base64.b64encode(PRIVATE.public_key().encrypt(key, OAEP)).decode()
    body = seal(key, b'{"a": 1}', b"POST /echo")
    r = client.post("/other", content=body, headers={"X-Seal-Key": wrapped, "Content-Type": "application/json"})
    assert r.status_code == 400  # sealed for /echo, sent to /other
    bad = base64.b64encode(base64.b64decode(body)[:-1] + b"x")
    assert client.post("/echo", content=bad, headers={"X-Seal-Key": wrapped}).status_code == 400
    assert client.post("/echo", content=body, headers={"X-Seal-Key": "not-a-key"}).status_code == 400


def test_plain_requests_pass_through():
    r = client.post("/echo", json={"a": 1})
    assert r.json() == {"got": {"a": 1}} and "x-sealed" not in r.headers
