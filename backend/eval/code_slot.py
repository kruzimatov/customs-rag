"""R91: a slot for the domain codes (acts titled "кодекс") on the embedding-2 rewrite search (dev, free).

  python -m eval.code_slot dev

R86: the Customs Code is the missing act in 11 of 40 multi-act misses; questions need a decree plus a general Code
article. Rule, general over the 4 code acts: when the top 12 holds no пункт of a code act, the best-ranked code пункт
is added as the 13th (vs the 13th ranked) or swapped in for the 12th (vs today's 12).
Keep rule, set before the run: gain with paired CI above 0 and mean > 0 in both dev halves.
"""
import json
import zlib

import numpy as np

from eval import hybrid_grid as hg  # first: sets the embedding-2 config before app modules load
from app.db import pool
from eval.models import FinalItem, load
from eval.stats import paired


def slot(ranked: list[str], codes: set[str], swap: bool) -> list[str] | None:
    """The 12 (swap) or 13 (add) shown with a code пункт guaranteed; None when nothing changes."""
    if any(c.split("/")[0] in codes for c in ranked[:12]):
        return None
    best = next((c for c in ranked[12:] if c.split("/")[0] in codes), None)
    if best is None:
        return None
    return ranked[:11] + [best] if swap else ranked[:12] + [best]


def dev() -> None:
    hg.use_rewrites("eval/score-dev-decide-strict-mini.jsonl")
    with pool.connection() as c:
        codes = {f"lex-{l}" for (l,) in c.execute("SELECT lex_id FROM documents WHERE title ILIKE '%кодекс%'")}
    cache = json.load(open(hg.VECTORS))
    arms, groups, changed = {"add (vs 13th ranked)": [], "swap (vs today's 12)": []}, [], 0
    for i in load("eval/golden/dev.jsonl", FinalItem):
        q = hg.text(i)
        if not i.citations or not q:
            continue
        r = hg.ranked(q, np.array(cache[f"{hg.KEY}|{q}"]), hg.TODAY)
        gold = {g.split("#")[0] for g in i.citations}
        share = lambda ids: len(gold & set(ids)) / len(gold)
        add, swap = slot(r, codes, False), slot(r, codes, True)
        changed += add is not None
        arms["add (vs 13th ranked)"].append((share(add or r[:13]), share(r[:13])))
        arms["swap (vs today's 12)"].append((share(swap or r[:12]), share(r[:12])))
        groups.append(i.group)
    half = [zlib.crc32(g.encode()) % 2 for g in groups]
    print(f"dev n={len(groups)}; code acts {sorted(codes)}; questions changed {changed}")
    for name, pairs in arms.items():
        a, b = [x for x, _ in pairs], [y for _, y in pairs]
        d = paired(a, b, groups)
        h = [np.mean([x - y for (x, y), s in zip(pairs, half) if s == side]) for side in (0, 1)]
        print(f"{name:<22} {np.mean(a):.3f} vs {np.mean(b):.3f} {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f}) halves {h[0]:+.3f} {h[1]:+.3f}")


if __name__ == "__main__":
    dev()
