"""R85: additive question split on gemini-embedding-2 (search only, dev; Google embeddings of sub-questions, under $0.01).

  python -m eval.split_fill dev RUN.jsonl    RUN gives the rewritten question each item is searched with

R41 replaced the list with a round-robin merge of sub-question searches and lost gold already found (-0.022 @12);
R43's additive variant (swap the last пункты for acts the list misses) gained on multi-act at 30. Here, on
embedding-2: keep today's first 12 - N, fill N slots with the best-ranked sub-question пункты whose act is not in the
kept part. Sub-questions are R41's saved gpt-4.1-mini splits (eval/decompose-dev.json); unsplit questions unchanged.
Keep rule, set before the run: gold@12 gain over all questions with paired CI above 0, mean > 0 in both dev halves.
"""
import json
import sys
import zlib
from itertools import zip_longest

import numpy as np

from eval import hybrid_grid as hg
from eval.models import FinalItem, load
from eval.stats import paired

FILLS = (2, 3, 4)
PARTS = "eval/decompose-dev.json"


def act(citation: str) -> str:
    return citation.split("/")[0]


def fill(base: list[str], subs: list[list[str]], n: int, top: int = 12) -> list[str]:
    """First top - n of base, then up to n пункты from acts not kept, taken round-robin by rank; base fills the rest."""
    out = base[: top - n]
    kept = {act(c) for c in out}
    for row in zip_longest(*subs):
        for c in row:
            if c and len(out) < top and c not in out and act(c) not in kept:
                out.append(c)
    return out + [c for c in base if c not in out][: top - len(out)]


def vectors(texts: list[str]) -> dict[str, np.ndarray]:
    from eval.gemini_embed import embed

    cache = json.load(open(hg.VECTORS))
    todo = sorted({t for t in texts if f"{hg.KEY}|{t}" not in cache})
    for t, v in zip(todo, embed(todo, "RETRIEVAL_QUERY") if todo else []):
        cache[f"{hg.KEY}|{t}"] = v.tolist()
    if todo:
        json.dump(cache, open(hg.VECTORS, "w"))
    print(f"{len(todo)} sub-questions embedded now")
    return {t: np.array(cache[f"{hg.KEY}|{t}"]) for t in texts}


def dev(run: str) -> None:
    hg.use_rewrites(run)
    parts = {k: v["parts"] for k, v in json.load(open(PARTS)).items() if len(v["parts"]) > 1}
    items = [i for i in load("eval/golden/dev.jsonl", FinalItem) if i.citations and hg.text(i)]
    vec = vectors([hg.text(i) for i in items] + [p for i in items for p in parts.get(i.id, [])])
    rows = []
    for i in items:
        base = hg.ranked(hg.text(i), vec[hg.text(i)], hg.TODAY)
        subs = [hg.ranked(p, vec[p], hg.TODAY)[:30] for p in parts.get(i.id, [])]
        gold = {c.split("#")[0] for c in i.citations}
        share = lambda r: len(gold & set(r[:12])) / len(gold)
        rows.append({"group": i.group, "multi": len({act(c) for c in gold}) > 1, "split": bool(subs),
                     "base": share(base), **{n: share(fill(base, subs, n)) for n in FILLS}})
    groups = [r["group"] for r in rows]
    half = [zlib.crc32(g.encode()) % 2 for g in groups]
    print(f"dev n={len(rows)} (split {sum(r['split'] for r in rows)}, multi-act {sum(r['multi'] for r in rows)}),"
          f" base gold@12 {np.mean([r['base'] for r in rows]):.3f}")
    for n in FILLS:
        d = paired([r[n] for r in rows], [r["base"] for r in rows], groups)
        halves = [np.mean([r[n] - r["base"] for r, h in zip(rows, half) if h == s]) for s in (0, 1)]
        sub = {k: np.mean([r[n] - r["base"] for r in rows if r["multi"] == m]) for k, m in (("multi", True), ("single", False))}
        print(f"fill {n}: @12 {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f}) halves {halves[0]:+.3f} {halves[1]:+.3f}"
              f" | multi-act {sub['multi']:+.3f} single-act {sub['single']:+.3f}")


def test() -> None:
    base = ["a/1", "a/2", "a/3", "b/1"]
    assert fill(base, [["a/9", "c/1"], ["d/1", "c/2"]], 2, top=4) == ["a/1", "a/2", "d/1", "c/1"]
    assert fill(base, [], 2, top=4) == base
    print("ok")


if __name__ == "__main__":
    test() if sys.argv[1] == "test" else dev(sys.argv[2])
