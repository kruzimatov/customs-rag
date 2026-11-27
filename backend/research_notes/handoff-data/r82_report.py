"""R82 report: flash vs gpt-4.1-mini rewrite. Clarification counts; multi-turn (H) gold@12 with embedding-2 search."""
import json
import os
import sys

os.environ |= {"GEMINI_EMBED": "2", "EMBED_MODEL": "gemini-embedding-2", "EMBED_DIMENSIONS": "1536", "EMBED_COLUMN": "embedding_gemini2"}
import numpy as np

from app import retrieval
from eval.gemini_embed import embed
from eval.models import FinalItem, load
from eval.stats import paired

rows = [json.loads(l) for l in open(sys.argv[1])]
gold = {i.id: i for i in load("eval/golden/dev.jsonl", FinalItem)}
asks = [r for r in rows if r["clarification"]]
print(f"{len(rows)} rows; flash asks back on {len(asks)}; by type: "
      + str({t: sum(r['type'] == t for r in asks) for t in sorted({r['type'] for r in rows})}))
for r in asks:
    print("  ASK", r["id"], r["type"], "|", r["turns"][-1][:90], "|", r["clarification"][:90])

h = [r for r in rows if r["type"] == "H" and gold[r["id"]].citations and not r["clarification"]]
skipped = sum(r["type"] == "H" for r in rows) - len(h)
vecs = embed([r["base"] for r in h] + [r["flash"] for r in h], "RETRIEVAL_QUERY")
at = {}
for arm, off in (("base", 0), ("flash", len(h))):
    at[arm] = []
    for n, r in enumerate(h):
        g = {c.split("#")[0] for c in gold[r["id"]].citations}
        ranked = list(dict.fromkeys(x.citation for x in retrieval.search(r[arm], vecs[off + n])))
        at[arm].append({k: len(g & set(ranked[:k])) / len(g) for k in (5, 12, 30)})
groups = [gold[r["id"]].group for r in h]
print(f"H items with gold: {len(h)} (skipped {skipped}: no gold or flash asked back)")
for k in (5, 12, 30):
    a, b = [x[k] for x in at["flash"]], [x[k] for x in at["base"]]
    d = paired(a, b, groups)
    print(f"gold@{k}: flash {np.mean(a):.3f} base {np.mean(b):.3f} diff {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f})")
