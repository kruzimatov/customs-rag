"""R95: sibling merge (HiChunk-style auto-merge with a cap) on the embedding-2 rewrite search (dev, free).

  python -m eval.sibling_merge dev RUN.jsonl    RUN gives the rewritten question each item is searched with

R93 diagnosis: missing multi-act gold is mostly sibling пункты of a procedure Decide was already shown part of
(cosine 0.90 to 0.95 to a shown пункт), ranking 31 to 250. Rule: a section (the id up to its last "/", e.g.
lex-X/pril-1) with at least T пункты in the top 12 adds its next C пункты by cosine to the query, not already shown.
R68 (whole sections) had no cap; R59/R89 neighbours fired on any single hit and only by number.
Keep rule, set before the run: gold shown vs adding as many next-ranked пункты, paired CI above 0 and mean > 0 in both
dev halves; reported for all items and multi-act.
"""
import json
import sys
import zlib
from collections import Counter

import numpy as np

from eval import hybrid_grid as hg  # first: sets the embedding-2 config before app modules load
from eval.models import FinalItem, load
from eval.split_fill import act
from eval.stats import paired

ARMS = [(2, 2), (2, 4), (3, 2), (3, 4)]  # (trigger T, cap C per section)
MAX_ADD = 6


def section(c: str) -> str:
    return c.split("#")[0].rsplit("/", 1)[0]


def siblings(conn, sec: str, vec, exclude: set[str], n: int) -> list[str]:
    rows = conn.execute(
        f"""SELECT split_part(id, '#', 1) p, min({hg.config.EMBED_COLUMN} <=> %s) d FROM chunks
            WHERE id LIKE %s GROUP BY p ORDER BY d LIMIT %s""", (vec, sec + "/%", n + len(exclude))).fetchall()
    return [p for p, _ in rows if p not in exclude and section(p) == sec][:n]


def merged(conn, top: list[str], vec, t: int, c: int) -> list[str]:
    counts = Counter(section(x) for x in top)
    add = []
    for sec, k in counts.most_common():
        if k >= t:
            add += siblings(conn, sec, vec, set(top) | set(add), c)
    return add[:MAX_ADD]


def dev(run: str) -> None:
    from app.db import pool

    hg.use_rewrites(run)
    cache = json.load(open(hg.VECTORS))
    rows = []
    with pool.connection() as conn:
        for i in load("eval/golden/dev.jsonl", FinalItem):
            q = hg.text(i)
            if not i.citations or not q:
                continue
            v = np.array(cache[f"{hg.KEY}|{q}"])
            r = hg.ranked(q, v, hg.TODAY)
            gold = {g.split("#")[0] for g in i.citations}
            share = lambda ids: len(gold & set(ids)) / len(gold)
            row = {"group": i.group, "multi": len({act(g) for g in gold}) > 1}
            for t, c in ARMS:
                add = merged(conn, r[:12], v, t, c)
                row[t, c] = (share(r[:12] + add), share(r[: 12 + len(add)]), len(add), len(gold & set(add)))
            rows.append(row)
    groups = [x["group"] for x in rows]
    half = [zlib.crc32(g.encode()) % 2 for g in groups]
    print(f"dev n={len(rows)}, multi-act {sum(x['multi'] for x in rows)}")
    for arm in ARMS:
        d = paired([x[arm][0] for x in rows], [x[arm][1] for x in rows], groups)
        h = [np.mean([x[arm][0] - x[arm][1] for x, s in zip(rows, half) if s == side]) for side in (0, 1)]
        m = [x for x in rows if x["multi"]]
        dm = paired([x[arm][0] for x in m], [x[arm][1] for x in m], [x["group"] for x in m])
        print(f"T{arm[0]} C{arm[1]}: merge {np.mean([x[arm][0] for x in rows]):.3f} vs next {np.mean([x[arm][1] for x in rows]):.3f}"
              f" {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f}) halves {h[0]:+.3f} {h[1]:+.3f}"
              f" | multi-act {dm.mean:+.3f} (CI {dm.ci[0]:+.3f} to {dm.ci[1]:+.3f})"
              f" | added {np.mean([x[arm][2] for x in rows]):.1f}/q, gold added {sum(x[arm][3] for x in rows)}")


def test() -> None:
    assert section("lex-1/pril-1/p-5#2") == "lex-1/pril-1" and section("lex-1/main/st-3") == "lex-1/main"
    print("ok")


if __name__ == "__main__":
    test() if sys.argv[1] == "test" else dev(sys.argv[2])
