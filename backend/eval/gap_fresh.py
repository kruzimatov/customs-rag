"""R99: gap search with a fresh flash judge on the embedding-2 rewrite search (dev, search only; paid: one flash
call per question, about $0.90 for 104).

  ANSWER_MODEL=gemini-3.8-flash ANSWER_BASE_URL=... ANSWER_API_KEY_ENV=GEMINI_API_KEY \
  python -m eval.gap_fresh dev RUN.jsonl

R93 reused R57's queries, written against the old OpenAI top 12, and tied with next-ranked (+0.013). Here the judge
(app/rag/gaps.find_gaps, app prompt GAPS) sees today's top 12, so its queries name what is missing now. Each query is
searched the same way; app/rag/gaps.fill adds up to 4 (2 of the first 5 new per query, unseen acts first).
Items: the 74 multi-act dev questions plus 30 single-act ones (seed 13, as R57). Judge output cached in OUT.
Keep rule, set before the run: multi-act gold shown vs adding as many next-ranked, paired CI above 0 and mean > 0 in
both halves; single-act controls get under 1 added non-gold пункт per question on average.
"""
import json
import random
import sys
import zlib
from pathlib import Path

import numpy as np

from eval import hybrid_grid as hg  # first: sets the embedding-2 config before app modules load
from eval.models import FinalItem, load
from eval.split_fill import act, vectors
from eval.stats import paired

OUT = Path("eval/gap-fresh-dev.json")
SEED, CONTROL = 13, 30


def items(run: str) -> list[FinalItem]:
    hg.use_rewrites(run)
    rows = sorted((i for i in load("eval/golden/dev.jsonl", FinalItem) if i.citations and hg.text(i)), key=lambda i: i.id)
    multi = lambda i: len({act(g) for g in i.citations}) > 1
    single = [i for i in rows if not multi(i)]
    return [i for i in rows if multi(i)] + random.Random(SEED).sample(single, CONTROL)


def dev(run: str) -> None:
    from app.graph import answer_llm as llm, listing  # flash via ANSWER_*; graph.llm is the OpenAI mini
    from app.rag.gaps import fill, find_gaps
    from app.retrieval import fetch_documents

    chosen = items(run)
    base_vec = vectors([hg.text(i) for i in chosen])
    done = json.loads(OUT.read_text()) if OUT.exists() else {}
    tops = {i.id: hg.ranked(hg.text(i), base_vec[hg.text(i)], hg.TODAY) for i in chosen}
    for i in chosen:
        if i.id not in done:
            done[i.id] = find_gaps(llm, hg.text(i), listing(fetch_documents(tops[i.id][:12])))
            OUT.write_text(json.dumps(done, ensure_ascii=False, indent=0))
    qvec = vectors([q for i in chosen for q in done[i.id]])
    rows = []
    for i in chosen:
        r = tops[i.id]
        add = fill(r[:12], [hg.ranked(q, qvec[q], hg.TODAY) for q in done[i.id]], 2, 5, 4)
        gold = {g.split("#")[0] for g in i.citations}
        share = lambda ids: len(gold & set(ids)) / len(gold)
        rows.append({"group": i.group, "multi": len({act(g) for g in gold}) > 1, "gap": share(r[:12] + add),
                     "next": share(r[: 12 + len(add)]), "base": share(r[:12]), "added": len(add),
                     "nongold": len(set(add) - gold), "queries": len(done[i.id])})
    m, s = [x for x in rows if x["multi"]], [x for x in rows if not x["multi"]]
    d = paired([x["gap"] for x in m], [x["next"] for x in m], [x["group"] for x in m])
    half = [zlib.crc32(x["group"].encode()) % 2 for x in m]
    h = [np.mean([x["gap"] - x["next"] for x, k in zip(m, half) if k == side]) for side in (0, 1)]
    print(f"multi-act n={len(m)}: base {np.mean([x['base'] for x in m]):.3f}, +gap {np.mean([x['gap'] for x in m]):.3f},"
          f" +next {np.mean([x['next'] for x in m]):.3f} | gap vs next {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f})"
          f" halves {h[0]:+.3f} {h[1]:+.3f} | queries {np.mean([x['queries'] for x in m]):.1f}/q, added {np.mean([x['added'] for x in m]):.1f}/q")
    print(f"single-act controls n={len(s)}: gap vs next {np.mean([x['gap'] - x['next'] for x in s]):+.3f},"
          f" judge flagged {sum(x['queries'] > 0 for x in s)}, non-gold added {np.mean([x['nongold'] for x in s]):.2f}/q (rule < 1)")


if __name__ == "__main__":
    dev(sys.argv[2])
