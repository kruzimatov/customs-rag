"""GateMiddleware: proxy secret required, client IP only from the proxy, /health open, big bodies refused."""
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.api.gate import GateMiddleware

app = FastAPI()
app.add_middleware(GateMiddleware, secret="s3cret", max_body=100, max_upload=1000)


@app.api_route("/ip", methods=["GET", "POST"])
def ip(request: Request):
    return {"ip": request.client.host}


@app.get("/health")
def health():
    return {"status": "ok"}


client = TestClient(app)
PROXY = {"X-Proxy-Secret": "s3cret", "X-Client-IP": "203.0.113.7"}


def test_direct_calls_are_refused_but_health_stays_open():
    assert client.get("/ip").status_code == 403
    assert client.get("/ip", headers={"X-Proxy-Secret": "wrong"}).status_code == 403
    assert client.get("/health").status_code == 200


def test_client_ip_comes_from_the_proxy_not_x_forwarded_for():
    r = client.get("/ip", headers={**PROXY, "X-Forwarded-For": "1.2.3.4"})
    assert r.json() == {"ip": "203.0.113.7"}


def test_big_bodies_are_refused():
    assert client.post("/ip", headers=PROXY, content=b"x" * 101).status_code == 413
    assert client.post("/ip", headers=PROXY, content=b"x" * 100).status_code == 200


def test_no_secret_means_open_for_dev():
    dev = FastAPI()
    dev.add_middleware(GateMiddleware, secret="", max_body=100, max_upload=1000)
    dev.get("/ip")(lambda: {"ok": True})
    assert TestClient(dev).get("/ip").status_code == 200


def test_admin_routes_take_bigger_bodies():
    @app.post("/api/v1/admin/upload")
    def upload():
        return {"ok": True}

    assert client.post("/api/v1/admin/upload", content=b"x" * 500, headers=PROXY).status_code == 200
    assert client.post("/api/v1/admin/upload", content=b"x" * 1001, headers=PROXY).status_code == 413
    assert client.post("/ip", content=b"x" * 500, headers=PROXY).status_code == 413
