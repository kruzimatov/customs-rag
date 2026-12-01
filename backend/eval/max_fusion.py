"""R94: RefWalk-style max fusion of the question and its sub-questions (search only, dev, free).

  python -m eval.max_fusion dev RUN.jsonl    RUN gives the rewritten question each item is searched with

R41/R85 merged sub-question lists by round-robin or slot fill and gained nothing beyond noise. Here each пункт scores
its best view: max(1 / (K + rank)) over the full question (weight 1) and each sub-question (weight W), so a пункт
ranked high by any single view rises even if the others miss it. Sub-questions: R41's saved splits (eval/decompose-dev.json).
Keep rule, set before the run: gold@12 gain over today with paired CI above 0 and mean > 0 in both dev halves.
"""
import json
import sys
import zlib

import numpy as np

from eval import hybrid_grid as hg  # first: sets the embedding-2 config before app modules load
from eval.models import FinalItem, load
from eval.split_fill import PARTS, act, vectors
from eval.stats import paired

K, WEIGHTS, DEPTH = 60, (0.5, 0.8, 1.0), 60


def fuse_max(main: list[str], subs: list[list[str]], w: float) -> list[str]:
    """Best weighted reciprocal rank over all views; ties keep the main list's order."""
    score = {c: 1 / (K + r) for r, c in enumerate(main[:DEPTH], 1)}
    for s in subs:
        for r, c in enumerate(s[:DEPTH], 1):
            score[c] = max(score.get(c, 0.0), w / (K + r))
    order = {c: i for i, c in enumerate(main)}
    return sorted(score, key=lambda c: (-score[c], order.get(c, len(order))))


def dev(run: str) -> None:
    hg.use_rewrites(run)
    parts = {k: v["parts"] for k, v in json.load(open(PARTS)).items() if len(v["parts"]) > 1}
    items = [i for i in load("eval/golden/dev.jsonl", FinalItem) if i.citations and hg.text(i)]
    vec = vectors([hg.text(i) for i in items] + [p for i in items for p in parts.get(i.id, [])])
    rows = []
    for i in items:
        base = hg.ranked(hg.text(i), vec[hg.text(i)], hg.TODAY)
        subs = [hg.ranked(p, vec[p], hg.TODAY) for p in parts.get(i.id, [])]
        gold = {c.split("#")[0] for c in i.citations}
        share = lambda r: len(gold & set(r[:12])) / len(gold)
        rows.append({"group": i.group, "multi": len({act(c) for c in gold}) > 1, "base": share(base),
                     **{w: share(fuse_max(base, subs, w)) for w in WEIGHTS}})
    groups = [r["group"] for r in rows]
    half = [zlib.crc32(g.encode()) % 2 for g in groups]
    print(f"dev n={len(rows)}, split {sum(1 for i in items if i.id in parts)}, base gold@12 {np.mean([r['base'] for r in rows]):.3f}")
    for w in WEIGHTS:
        d = paired([r[w] for r in rows], [r["base"] for r in rows], groups)
        halves = [np.mean([r[w] - r["base"] for r, h in zip(rows, half) if h == s]) for s in (0, 1)]
        multi = np.mean([r[w] - r["base"] for r in rows if r["multi"]])
        print(f"max W={w}: @12 {np.mean([r[w] for r in rows]):.3f} {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f})"
              f" halves {halves[0]:+.3f} {halves[1]:+.3f} | multi-act {multi:+.3f}")


def test() -> None:
    assert fuse_max(["a", "b", "c"], [["c"]], 1.0)[:2] == ["a", "c"]
    assert fuse_max(["a", "b", "c"], [["c"]], 0.5) == ["a", "b", "c"]
    print("ok")


if __name__ == "__main__":
    test() if sys.argv[1] == "test" else dev(sys.argv[2])
