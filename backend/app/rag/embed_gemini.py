"""Gemini Embedding 2 client shared by corpus ingest and live retrieval.

Gemini Embedding 2 uses text prefixes, rather than a ``taskType`` request field,
for asymmetric retrieval.  The same prefixes must be used when embedding the
corpus and a user query.
"""
import json
import logging
import os
import time
import urllib.error
import urllib.request
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from app import config, keys

log = logging.getLogger(__name__)

Role = Literal["query", "document"]
_PREFIX = {
    "query": "task: search result | query: ",
    "document": "title: none | text: ",
}


class _Embedding(BaseModel):
    values: list[float] = Field(min_length=1)


class _BatchResponse(BaseModel):
    embeddings: list[_Embedding]


def pieces(text: str, size: int | None = None) -> list[str]:
    """Split long legal chunks on line boundaries before their vectors are averaged."""
    size = size or config.GEMINI_EMBED_PIECE_CHARS
    out: list[str] = []
    current = ""
    for line in text.splitlines():
        for part in (line[i : i + size] for i in range(0, max(len(line), 1), size)):
            if current and len(current) + len(part) + 1 > size:
                out.append(current)
                current = part
            else:
                current = f"{current}\n{part}" if current else part
    return out + ([current] if current else [])


def _key() -> str:
    key = os.environ.get(config.GEMINI_API_KEY_ENV)
    if not key:
        raise RuntimeError(f"{config.GEMINI_API_KEY_ENV} is required when EMBED_PROVIDER=gemini")
    return key


def _post(body: dict[str, object]) -> _BatchResponse:
    if config.GEMINI_EMBED_ROUTE == "openrouter":
        return _post_openrouter(body)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.EMBED_MODEL}:batchEmbedContents"
    request = urllib.request.Request(
        url,
        json.dumps(body).encode(),
        {"Content-Type": "application/json", "x-goog-api-key": _key()},
    )
    return _BatchResponse.model_validate(_send(request))


def _post_openrouter(body: dict[str, object]) -> _BatchResponse:
    """The same model through OpenRouter; its vectors match Google's (cosine 1.0 on saved query vectors, 30 Nov)."""
    key = keys.openrouter(config.OPENROUTER_API_KEY_ENV)
    if not key:
        raise RuntimeError(f"{config.OPENROUTER_API_KEY_ENV} is required when GEMINI_EMBED_ROUTE=openrouter")
    requests = body["requests"]
    payload = {
        "model": f"google/{config.EMBED_MODEL}",
        "input": [r["content"]["parts"][0]["text"] for r in requests],
        "dimensions": requests[0]["outputDimensionality"],
    }
    request = urllib.request.Request(
        f"{config.OPENROUTER_BASE_URL}/embeddings",
        json.dumps(payload).encode(),
        {"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    data = sorted(_send(request)["data"], key=lambda item: item["index"])
    return _BatchResponse(embeddings=[_Embedding(values=item["embedding"]) for item in data])


def _send(request: urllib.request.Request) -> dict:
    for attempt in range(config.GEMINI_EMBED_RETRIES):
        try:
            with urllib.request.urlopen(request, timeout=config.EMBED_TIMEOUT) as response:
                return json.load(response)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as error:
            code = getattr(error, "code", None)
            if code not in (None, 429, 500, 503) or attempt == config.GEMINI_EMBED_RETRIES - 1:
                raise
            log.warning("Gemini embedding request failed (%s), retry %d", code or error, attempt + 1)
            time.sleep(2**attempt)
    raise RuntimeError("unreachable")


def _unit(vector: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vector))
    if not norm:
        raise ValueError("Gemini returned a zero embedding vector")
    return vector / norm


def embed(texts: list[str], role: Role) -> list[np.ndarray]:
    """Return one normalized vector per text, averaging vectors of long pieces."""
    flat = [(index, part) for index, text in enumerate(texts) for part in pieces(text)]
    vectors: list[np.ndarray] = []
    for start in range(0, len(flat), config.GEMINI_EMBED_BATCH):
        requests = [
            {
                "model": f"models/{config.EMBED_MODEL}",
                "content": {"parts": [{"text": _PREFIX[role] + part}]},
                "outputDimensionality": config.EMBED_DIMENSIONS,
            }
            for _, part in flat[start : start + config.GEMINI_EMBED_BATCH]
        ]
        response = _post({"requests": requests})
        if len(response.embeddings) != len(requests):
            raise ValueError("Gemini returned a different number of embeddings than requested")
        vectors.extend(_unit(np.array(item.values, dtype=np.float32)) for item in response.embeddings)
    grouped: list[list[np.ndarray]] = [[] for _ in texts]
    for (index, _), vector in zip(flat, vectors, strict=True):
        grouped[index].append(vector)
    return [_unit(np.mean(group, axis=0)) for group in grouped]


def query(question: str) -> np.ndarray:
    """Embed one retrieval query with the prefix used for the corpus column."""
    return embed([question], "query")[0]


def documents(texts: list[str]) -> list[np.ndarray]:
    """Embed corpus text with the document prefix used by live retrieval."""
    return embed(texts, "document")
