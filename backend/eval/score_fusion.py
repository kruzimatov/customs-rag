"""R100: relative score fusion (Weaviate's hybrid option) vs our weighted RRF (dev, free).

  python -m eval.score_fusion dev RUN.jsonl

Each side's raw scores (ts_rank_cd for keywords, 1 - cosine distance for vectors, 200 rows each) are min-max scaled
to 0..1 within the question; fused = A * vector + (1 - A) * keyword, a row missing from a side scores 0 there.
RRF uses only rank positions, so a clear top hit and a near tie look the same; score fusion keeps that gap.
Both the question vector (today) and the R98 HyDE mix vector are tried; baseline is today's RRF on the same vector.
Keep rule, set before the run: gold@12 gain over RRF with the same vector, paired CI above 0, mean > 0 in both halves.
"""
import json
import sys
import zlib
from collections import defaultdict

import numpy as np

from eval import hybrid_grid as hg  # first: sets the embedding-2 config before app modules load
from eval.bm25_grid import DEPTH, fuse
from eval.hyde_e2 import OUT as HYDE
from eval.models import FinalItem, load
from eval.split_fill import vectors
from eval.stats import paired

ALPHAS = (0.5, 0.65, 0.75, 0.85)


def scaled(rows: list[tuple[str, float]]) -> dict[str, float]:
    if not rows:
        return {}
    lo, hi = min(s for _, s in rows), max(s for _, s in rows)
    return {i: (s - lo) / (hi - lo) if hi > lo else 1.0 for i, s in rows}


def score_fuse(kw: list[tuple[str, float]], vec: list[tuple[str, float]], a: float) -> list[str]:
    k, v = scaled(kw), scaled(vec)
    score = defaultdict(float)
    for i in k.keys() | v.keys():
        score[i] = a * v.get(i, 0.0) + (1 - a) * k.get(i, 0.0)
    return list(dict.fromkeys(i.split("#")[0] for i in sorted(score, key=score.get, reverse=True)))


def dev(run: str) -> None:
    from app.db import pool
    from app.retrieval import _or_query

    hg.use_rewrites(run)
    fake = json.loads(HYDE.read_text())
    items = [i for i in load("eval/golden/dev.jsonl", FinalItem) if i.citations and hg.text(i) and hg.text(i) in fake]
    vec = vectors([hg.text(i) for i in items] + [fake[hg.text(i)] for i in items])
    rows = []
    with pool.connection() as c:
        for i in items:
            q = hg.text(i)
            kw = c.execute("""SELECT id, ts_rank_cd(tsv, q, 1) FROM chunks, to_tsquery('russian', %(w)s) q,
                              plainto_tsquery('russian', %(t)s) a WHERE tsv @@ q
                              ORDER BY tsv @@ a DESC, ts_rank_cd(tsv, q, 1) DESC LIMIT %(n)s""",
                           {"w": _or_query(q), "t": q, "n": DEPTH}).fetchall()
            v, h = vec[q], vec[fake[q]]
            gold = {g.split("#")[0] for g in i.citations}
            share = lambda r: len(gold & set(r[:12])) / len(gold)
            row = {"group": i.group}
            for name, x in (("question", v), ("mix", (v / np.linalg.norm(v) + h / np.linalg.norm(h)) / 2)):
                vs = c.execute(f"SELECT id, 1 - ({hg.config.EMBED_COLUMN} <=> %s) FROM chunks ORDER BY {hg.config.EMBED_COLUMN} <=> %s LIMIT %s",
                               (x, x, DEPTH)).fetchall()
                row[name, "rrf"] = share(fuse([r[0] for r in kw], [r[0] for r in vs], 1.0))
                for a in ALPHAS:
                    row[name, a] = share(score_fuse(kw, vs, a))
            rows.append(row)
    groups = [x["group"] for x in rows]
    half = [zlib.crc32(g.encode()) % 2 for g in groups]
    print(f"dev n={len(rows)}")
    for name in ("question", "mix"):
        base = [x[name, "rrf"] for x in rows]
        print(f"{name} vector, RRF 1:3: @12 {np.mean(base):.3f}")
        for a in ALPHAS:
            new = [x[name, a] for x in rows]
            d = paired(new, base, groups)
            h = [np.mean([n - b for n, b, k in zip(new, base, half) if k == s]) for s in (0, 1)]
            print(f"  score fusion A={a}: {np.mean(new):.3f} {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f}) halves {h[0]:+.3f} {h[1]:+.3f}")


def test() -> None:
    assert score_fuse([("a", 2.0), ("b", 1.0)], [("b", 0.9), ("c", 0.5)], 0.75)[0] == "b"
    assert scaled([("x", 3.0)]) == {"x": 1.0}
    print("ok")


if __name__ == "__main__":
    test() if sys.argv[1] == "test" else dev(sys.argv[2])
