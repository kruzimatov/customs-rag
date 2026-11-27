"""R93: R57's saved gap queries rerun on the embedding-2 rewrite search (dev, free apart from embedding the queries).

  python -m eval.gap_recheck dev

R57 (OpenAI search + cross-encoder): gap queries lifted multi-act gold shown +0.078 (CI +0.043 to +0.113), +0.067
over adding the same number of next пункты. Here: base = embedding-2 top 12; each saved query is searched the same
way; from each, up to 2 of its first 5 new пункты, unseen acts first, queries taking turns, at most 4 added (the app's
rule in app/rag/gaps.py). The queries were written against the old top 12, so some gaps may already be filled.
Keep rule, set before the run: multi-act gold shown vs adding as many next-ranked пункты, paired CI above 0.
"""
import json

import numpy as np

from eval import hybrid_grid as hg  # first: sets the embedding-2 config before app modules load
from eval.models import FinalItem, load
from eval.split_fill import vectors
from eval.stats import paired

PER_QUERY, LOOK, MAX_ADD = 2, 5, 4


def additions(top: list[str], lists: list[list[str]]) -> list[str]:
    """Up to MAX_ADD new пункты: per query its first LOOK new ones, unseen acts first, PER_QUERY each, queries in turn."""
    act = lambda c: c.split("/")[0]
    seen_acts = {act(c) for c in top}
    picks = []
    for l in lists:
        new = [c for c in l if c not in top][:LOOK]
        picks.append(sorted(new, key=lambda c: act(c) in seen_acts)[:PER_QUERY])
    out = []
    for row in zip(*[p + [None] * (PER_QUERY - len(p)) for p in picks]) if picks else []:
        out += [c for c in row if c and c not in out]
    return out[:MAX_ADD]


def dev() -> None:
    hg.use_rewrites("eval/score-dev-decide-strict-mini.jsonl")
    saved = json.load(open("eval/gap-dev.json"))
    items = [i for i in load("eval/golden/dev.jsonl", FinalItem) if i.id in saved and i.citations and hg.text(i)]
    vec = vectors([hg.text(i) for i in items] + [q for i in items for q in saved[i.id]["queries"]])
    rows = []
    for i in items:
        r = hg.ranked(hg.text(i), vec[hg.text(i)], hg.TODAY)
        add = additions(r[:12], [hg.ranked(q, vec[q], hg.TODAY) for q in saved[i.id]["queries"]])
        gold = {g.split("#")[0] for g in i.citations}
        share = lambda ids: len(gold & set(ids)) / len(gold)
        rows.append({"group": i.group, "multi": len({g.split("/")[0] for g in gold}) > 1, "added": len(add),
                     "gold_added": len(gold & set(add)), "gap": share(r[:12] + add), "next": share(r[: 12 + len(add)]),
                     "base": share(r[:12])})
    for name, sub in (("multi-act", [x for x in rows if x["multi"]]), ("single-act", [x for x in rows if not x["multi"]])):
        g = [x["group"] for x in sub]
        d = paired([x["gap"] for x in sub], [x["next"] for x in sub], g)
        print(f"{name} n={len(sub)}: base {np.mean([x['base'] for x in sub]):.3f}, +gap {np.mean([x['gap'] for x in sub]):.3f},"
              f" +next {np.mean([x['next'] for x in sub]):.3f} | gap vs next {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f})"
              f" | added {np.mean([x['added'] for x in sub]):.1f}/q, gold among added {sum(x['gold_added'] for x in sub)}")


if __name__ == "__main__":
    dev()
