"""Refactor check: rerun a saved run from caches only and require identical rows.

  python -m eval.replay BASE.jsonl GOLDEN.jsonl   e.g. eval/score-val-fixed12-decide-41.jsonl eval/golden/val.jsonl

The API key is replaced by an invalid one and query vectors come only from eval/.query-vectors.json, so a changed
prompt or schema fails instead of costing money. Single-turn items of GOLDEN that BASE holds are replayed with
BASE's пункты (score.py --fixed); status, citations, answer, shown пункты, picks and route must match BASE.
"""
import os

for _key in ("OPENAI_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY"):  # before .env loads: a cache miss raises, nothing is paid
    os.environ[_key] = "sk-invalid-replay"

import sys
import tempfile
from pathlib import Path

import numpy as np

from app import config, retrieval
from eval.models import FinalItem, RunRow, dump, load
from eval.tune_retrieval import VECTORS

FIELDS = ("status", "cited", "answer", "retrieved", "selected", "route")


def cached_vector(question: str) -> np.ndarray:
    import json

    vectors = cached_vector.__dict__.setdefault("all", json.loads(VECTORS.read_text()))
    return np.array(vectors[f"{config.EMBED_MODEL}:{config.EMBED_DIMENSIONS}|{question}"])  # KeyError on a miss


def differences(base: list[RunRow], new: list[RunRow]) -> list[str]:
    old = {r.id: r for r in base}
    return [r.id for r in new if any(getattr(r, f) != getattr(old[r.id], f) for f in FIELDS)]


def main(base_path: str, golden_path: str) -> int:
    from eval import score

    retrieval.query_vector = cached_vector
    base = {r.id: r for r in load(base_path, RunRow)}
    items = [i for i in load(golden_path, FinalItem) if len(i.turns) == 1 and i.id in base]
    tmp = Path(tempfile.mkdtemp())
    dump(tmp / "items.jsonl", items)
    score.run(str(tmp / "out.jsonl"), str(tmp / "items.jsonl"), fixed=base_path)
    new = load(tmp / "out.jsonl", RunRow)
    diff = differences([base[r.id] for r in new], new)
    print(f"replay: {len(new) - len(diff)} of {len(new)} identical on {', '.join(FIELDS)}" + (f"; differ: {diff}" if diff else ""))
    return 1 if diff else 0


def selftest():
    row = lambda i, status: RunRow(id=i, type="B", expected_status="answered", gold=[], status=status, cited=[], retrieved=[], answer="", seconds=0)
    assert differences([row("a", "answered"), row("b", "answered")], [row("a", "answered"), row("b", "not_found")]) == ["b"]
    print("ok")


if __name__ == "__main__":
    sys.exit(selftest() if sys.argv[1:] == ["test"] else main(*sys.argv[1:]))
