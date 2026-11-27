"""R96: section nodes as the mean of their пункт vectors (search only, dev, free; RAPTOR / summary-node idea).

  python -m eval.section_nodes dev RUN.jsonl

R95 check: 79 of 124 missing multi-act gold пункты sit in a section with nothing in the top 12. A section vector
(normalised mean of its пункты' embedding-2 vectors) is searched with the query; the S best sections not already in
the top 12 each add their P пункты closest to the query. Compared with adding as many next-ranked пункты.
Free stand-in for LLM-written section summaries (about $2 to $3): if mean vectors cannot find the sections, skip those.
Keep rule, set before the run: paired CI above 0 and mean > 0 in both dev halves, overall; multi-act reported.
"""
import json
import sys
import zlib
from collections import defaultdict

import numpy as np

from eval import hybrid_grid as hg  # first: sets the embedding-2 config before app modules load
from eval.models import FinalItem, load
from eval.sibling_merge import section
from eval.split_fill import act
from eval.stats import paired

ARMS = [(1, 2), (2, 1), (2, 2), (3, 1)]  # (sections S, пункты P each)


def load_vectors(conn) -> tuple[list[str], np.ndarray, dict[str, list[str]], dict[str, np.ndarray]]:
    rows = conn.execute(f"SELECT split_part(id, '#', 1), {hg.config.EMBED_COLUMN}::text FROM chunks").fetchall()
    by_p: dict[str, list[np.ndarray]] = defaultdict(list)
    for p, v in rows:
        by_p[p].append(np.array(json.loads(v)))
    punkt = {p: np.mean(vs, axis=0) for p, vs in by_p.items()}
    members: dict[str, list[str]] = defaultdict(list)
    for p in punkt:
        members[section(p)].append(p)
    secs = list(members)
    m = np.array([np.mean([punkt[p] for p in members[s]], axis=0) for s in secs])
    return secs, m / np.linalg.norm(m, axis=1, keepdims=True), members, punkt


def additions(q, top, secs, svec, members, punkt, s, p) -> list[str]:
    shown = {section(x) for x in top}
    out = []
    for j in np.argsort(-(svec @ q)):
        if secs[j] in shown:
            continue
        out += sorted(members[secs[j]], key=lambda x: -float(punkt[x] @ q))[:p]
        if len(out) >= s * p:
            break
    return out[: s * p]


def dev(run: str) -> None:
    from app.db import pool

    hg.use_rewrites(run)
    cache = json.load(open(hg.VECTORS))
    with pool.connection() as conn:
        secs, svec, members, punkt = load_vectors(conn)
    print(f"{len(secs)} sections")
    rows = []
    for i in load("eval/golden/dev.jsonl", FinalItem):
        q = hg.text(i)
        if not i.citations or not q:
            continue
        v = np.array(cache[f"{hg.KEY}|{q}"])
        r = hg.ranked(q, v, hg.TODAY)
        gold = {g.split("#")[0] for g in i.citations}
        share = lambda ids: len(gold & set(ids)) / len(gold)
        row = {"group": i.group, "multi": len({act(g) for g in gold}) > 1}
        for s, p in ARMS:
            add = additions(v, r[:12], secs, svec, members, punkt, s, p)
            row[s, p] = (share(r[:12] + add), share(r[: 12 + len(add)]), len(gold & set(add)))
        rows.append(row)
    groups = [x["group"] for x in rows]
    half = [zlib.crc32(g.encode()) % 2 for g in groups]
    m = [x for x in rows if x["multi"]]
    for arm in ARMS:
        d = paired([x[arm][0] for x in rows], [x[arm][1] for x in rows], groups)
        dm = paired([x[arm][0] for x in m], [x[arm][1] for x in m], [x["group"] for x in m])
        h = [np.mean([x[arm][0] - x[arm][1] for x, k in zip(rows, half) if k == side]) for side in (0, 1)]
        print(f"S{arm[0]} P{arm[1]}: {np.mean([x[arm][0] for x in rows]):.3f} vs next {np.mean([x[arm][1] for x in rows]):.3f}"
              f" {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f}) halves {h[0]:+.3f} {h[1]:+.3f}"
              f" | multi-act {dm.mean:+.3f} (CI {dm.ci[0]:+.3f} to {dm.ci[1]:+.3f}) | gold added {sum(x[arm][2] for x in rows)}")


if __name__ == "__main__":
    dev(sys.argv[2])
