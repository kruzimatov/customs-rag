import numpy as np

from app.rag import embed_gemini


def test_pieces_keeps_line_boundaries_and_limits_size():
    assert embed_gemini.pieces("a\nb\nc", 3) == ["a\nb", "c"]
    assert embed_gemini.pieces("x" * 7, 3) == ["xxx", "xxx", "x"]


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
