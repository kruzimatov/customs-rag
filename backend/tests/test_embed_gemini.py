import json

import numpy as np

from app.rag import embed_gemini


def test_pieces_keeps_line_boundaries_and_limits_size():
    assert embed_gemini.pieces("a\nb\nc", 3) == ["a\nb", "c"]
    assert embed_gemini.pieces("x" * 7, 3) == ["xxx", "xxx", "x"]


def test_openrouter_route_sends_same_model_prefix_and_size_and_keeps_order(monkeypatch):
    sent = []

    def fake_send(request):
        sent.append(json.loads(request.data))
        return {"data": [{"index": 1, "embedding": [0.0, 2.0]}, {"index": 0, "embedding": [3.0, 0.0]}]}

    monkeypatch.setattr(embed_gemini, "_send", fake_send)
    monkeypatch.setattr(embed_gemini.config, "GEMINI_EMBED_ROUTE", "openrouter")
    monkeypatch.setenv(embed_gemini.config.OPENROUTER_API_KEY_ENV, "test-key")
    first, second = embed_gemini.embed(["a", "b"], "query")
    assert sent[0]["model"] == f"google/{embed_gemini.config.EMBED_MODEL}"
    assert sent[0]["input"] == ["task: search result | query: a", "task: search result | query: b"]
    assert sent[0]["dimensions"] == embed_gemini.config.EMBED_DIMENSIONS
    assert np.allclose(first, [1.0, 0.0]) and np.allclose(second, [0.0, 1.0])


def test_embed_applies_official_prefix_and_averages_long_text(monkeypatch):
    calls = []

    class Response:
        def __init__(self, count):
            self.embeddings = [type("Embedding", (), {"values": [float(n + 1), 0.0]}) for n in range(count)]

    def fake_post(body):
        calls.append(body)
        return Response(len(body["requests"]))

    monkeypatch.setattr(embed_gemini, "_post", fake_post)
    monkeypatch.setattr(embed_gemini.config, "GEMINI_EMBED_PIECE_CHARS", 3)
    vector = embed_gemini.embed(["abcdef"], "document")[0]
    assert calls[0]["requests"][0]["content"]["parts"][0]["text"] == "title: none | text: abc"
    assert np.allclose(vector, [1.0, 0.0])
