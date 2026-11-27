"""R89: three dropped search ideas rechecked on the embedding-2 rewrite search without the cross-encoder (dev, free).

  python -m eval.recheck_e2 dev

- quota: R83's grid (acts 2 to 6 x per_act 1 to 2) applied to the first 12, on the rewrite (R83 used the raw last turn).
- links: R70/R72 forward references: up to 2 пункты the top 12 cite by number, added (14 shown), vs the next 2 ranked.
- neighbours: пункты within 1 or 2 numbers of the top 3 in the same act, added, vs the same number of next ranked.
Keep rule, set before the run: gain vs its fair baseline with paired CI above 0 and mean > 0 in both dev halves.
"""
import json
import zlib
from types import SimpleNamespace

import numpy as np

from eval import hybrid_grid as hg  # first: it sets the embedding-2 config before app modules load
from app.retrieval import neighbour_ids
from eval.act_quota import links, quota, texts
from eval.models import FinalItem, load
from eval.stats import paired


def dev() -> None:
    from app.db import pool

    hg.use_rewrites("eval/score-dev-decide-strict-mini.jsonl")
    cache = json.load(open(hg.VECTORS))
    with pool.connection() as c:
        exists = {r[0] for r in c.execute("SELECT DISTINCT split_part(id, '#', 1) FROM chunks")}
    arms: dict[str, list[tuple[float, float]]] = {}
    groups, rows = [], 0
    for i in load("eval/golden/dev.jsonl", FinalItem):
        q = hg.text(i)
        if not i.citations or not q:
            continue
        r = hg.ranked(q, np.array(cache[f"{hg.KEY}|{q}"]), hg.TODAY)
        gold = {g.split("#")[0] for g in i.citations}
        share = lambda ids: len(gold & set(ids)) / len(gold)
        add = lambda name, new, base: arms.setdefault(name, []).append((share(new), share(base)))
        groups.append(i.group)
        ranked = [SimpleNamespace(id=c, lex_id=c.split("/")[0]) for c in r]
        for a in range(2, 7):
            for p in (1, 2):
                add(f"quota acts {a} per_act {p}", quota(ranked, a, p, k=12), r[:12])
        extra = links(r[:12], texts(set(r[:12])), exists, 2)
        add("links +2 vs next 2", r[:12] + extra, r[: 12 + len(extra)])
        for span in (1, 2):
            nb = [n for n in neighbour_ids(r[:3], span, set(r[:12])) if n in exists]
            add(f"neighbours +-{span} of top 3", r[:12] + nb, r[: 12 + len(nb)])
    half = [zlib.crc32(g.encode()) % 2 for g in groups]
    print(f"dev n={len(groups)}, base gold@12 {np.mean([b for _, b in next(iter(arms.values()))]):.3f}")
    for name, pairs in arms.items():
        a, b = [x for x, _ in pairs], [y for _, y in pairs]
        d = paired(a, b, groups)
        h = [np.mean([x - y for (x, y), s in zip(pairs, half) if s == side]) for side in (0, 1)]
        print(f"{name:<26} {np.mean(a):.3f} vs {np.mean(b):.3f} {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f}) halves {h[0]:+.3f} {h[1]:+.3f}")


if __name__ == "__main__":
    dev()
