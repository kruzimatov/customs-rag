"""R84: hybrid search settings retuned for gemini-embedding-2 (free: cached query vectors, local SQL, no reranker).

  python -m eval.hybrid_grid dev          the fixed grid below on dev, paired vs today's settings, both dev halves
  python -m eval.hybrid_grid val NAME     one setting vs today on val (run once, for the dev winner only)
  --rewrite RUN.jsonl                     search with that saved run's rewritten question (what the app searches with)
                                          instead of the last turn; uncached rewrites are embedded (Google, under $0.01)

Settings were tuned on OpenAI vectors (R18, R19); embedding-2 alone is much stronger (R80), so the keyword weight,
RRF k and the inside-act search may no longer fit. Keep rule, set before the run: dev gold@12 gain with paired CI
above 0 that also holds (mean > 0) in both halves of dev's groups; then val gain > 0 for that one setting.
Without --rewrite the search text is the last user turn, as in R80 (cached vectors).
"""
import json
import os
import sys
import zlib

os.environ |= {"GEMINI_EMBED": "2", "EMBED_MODEL": "gemini-embedding-2", "EMBED_DIMENSIONS": "1536", "EMBED_COLUMN": "embedding_gemini2"}

import numpy as np

from app import config, retrieval
from eval.models import FinalItem, load
from eval.stats import paired

TODAY = {"KEYWORD_WEIGHT": 1.0, "VECTOR_WEIGHT": 3.0, "RRF_K": 60, "INSIDE_ACTS": 5}
# weights must be floats: SEARCH divides %(wk)s / (%(rrf)s + r), and ints there make Postgres do integer division (all 0)
GRID = {f"kw{wk}:vec{wv} k{k} inside{a}": {"KEYWORD_WEIGHT": float(wk), "VECTOR_WEIGHT": float(wv), "RRF_K": k, "INSIDE_ACTS": a}
        for wk, wv in ((0, 1), (1, 6), (1, 3), (1, 1)) for k in (20, 60) for a in (0, 5)}
KS = (5, 12, 30)


def ranked(question: str, vector: np.ndarray, setting: dict) -> list[str]:
    for name, value in setting.items():
        setattr(config, name, value)
    return list(dict.fromkeys(h.citation for h in retrieval.search(question, vector)))


REWRITES: dict[str, str] = {}  # item id -> saved rewritten question; empty: search with the last turn
VECTORS = "eval/.query-vectors.json"
KEY = f"{config.EMBED_MODEL}:{config.EMBED_DIMENSIONS}"


def text(item: FinalItem) -> str | None:
    return REWRITES.get(item.id) if REWRITES else item.turns[-1]


def use_rewrites(run: str) -> None:
    """Search texts from a saved run; rewrites without a cached embedding-2 vector are embedded once (paid, tiny)."""
    from eval.gemini_embed import embed
    from eval.score import RunRow

    REWRITES.update({r.id: r.question for r in load(run, RunRow) if r.question})
    cache = json.load(open(VECTORS))
    todo = sorted({q for q in REWRITES.values() if f"{KEY}|{q}" not in cache})
    for q, v in zip(todo, embed(todo, "RETRIEVAL_QUERY") if todo else []):
        cache[f"{KEY}|{q}"] = v.tolist()
    if todo:
        json.dump(cache, open(VECTORS, "w"))
    print(f"{len(REWRITES)} rewrites from {run}; {len(todo)} embedded now")


def shares(split: str, setting: dict) -> tuple[list[dict[int, float]], list[str]]:
    cache = json.load(open(VECTORS))
    items = [i for i in load(f"eval/golden/{split}.jsonl", FinalItem) if i.citations and f"{KEY}|{text(i)}" in cache]
    out = []
    for i in items:
        r, gold = ranked(text(i), np.array(cache[f"{KEY}|{text(i)}"]), setting), {c.split("#")[0] for c in i.citations}
        out.append({k: len(gold & set(r[:k])) / len(gold) for k in KS})
    return out, [i.group for i in items]


def compare(a: list[dict], b: list[dict], groups: list[str], k: int):
    return paired([x[k] for x in a], [x[k] for x in b], groups)


def dev() -> None:
    base, groups = shares("dev", TODAY)
    half = [zlib.crc32(g.encode()) % 2 for g in groups]
    print(f"dev n={len(groups)}, today @12 {np.mean([x[12] for x in base]):.3f}")
    for name, s in GRID.items():
        new, _ = shares("dev", s)
        d = compare(new, base, groups, 12)
        halves = [np.mean([n[12] - o[12] for n, o, h in zip(new, base, half) if h == side]) for side in (0, 1)]
        print(f"{name:<26} @12 {np.mean([x[12] for x in new]):.3f} {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f})"
              f" halves {halves[0]:+.3f} {halves[1]:+.3f} | @5 {compare(new, base, groups, 5).mean:+.3f}"
              f" @30 {compare(new, base, groups, 30).mean:+.3f}", flush=True)


def val(name: str) -> None:
    base, groups = shares("val", TODAY)
    new, _ = shares("val", GRID[name])
    for k in KS:
        d = compare(new, base, groups, k)
        print(f"val n={len(groups)} {name} @{k}: {np.mean([x[k] for x in new]):.3f} vs today {np.mean([x[k] for x in base]):.3f}"
              f" {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f})")


if __name__ == "__main__":
    assert any(s == TODAY for s in GRID.values()), "today's setting must be in the grid"
    args = sys.argv[1:]
    if "--rewrite" in args:
        use_rewrites(args.pop(args.index("--rewrite") + 1))
        args.remove("--rewrite")
    dev() if args[0] == "dev" else val(args[1])
