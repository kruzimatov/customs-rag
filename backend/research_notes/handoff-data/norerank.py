"""Search only (no cross-encoder): Gemini vs OpenAI vectors, gold@5/12/30, dev+val. Free: cached vectors, local SQL."""
import json, os, subprocess, sys
import numpy as np
arm = sys.argv[1]
if arm == "report":
    from eval.stats import paired
    rows = {a: {json.loads(l)["id"]: json.loads(l) for l in open(f"/tmp/nr-{a}.jsonl".replace("/tmp", os.path.dirname(__file__)))} for a in ("gemini", "openai", "gemini2")}
    ids = sorted(set(rows["gemini"]) & set(rows["openai"]) & set(rows["gemini2"]))
    g = [rows["openai"][i]["group"] for i in ids]
    sh = lambda r, k: len(set(r["gold"]) & set(r["ranked"][:k])) / len(r["gold"])
    for k in (5, 12, 30):
        a, b, c = ([sh(rows[x][i], k) for i in ids] for x in ("gemini2", "openai", "gemini"))
        d, e = paired(a, b, g), paired(a, c, g)
        print(f"search only, n={len(ids)} gold@{k}: gemini2 {np.mean(a):.3f} openai {np.mean(b):.3f} gemini001 {np.mean(c):.3f} | g2-openai {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f}) | g2-001 {e.mean:+.3f} (CI {e.ci[0]:+.3f} to {e.ci[1]:+.3f})")
    sys.exit()
if arm == "gemini":
    os.environ |= {"EMBED_MODEL": "gemini-embedding-001", "EMBED_COLUMN": "embedding_gemini"}
if arm == "gemini2":
    os.environ |= {"EMBED_MODEL": "gemini-embedding-2", "EMBED_COLUMN": "embedding_gemini2"}
from app import config, retrieval
from eval.models import FinalItem, load
cache = json.load(open("eval/.query-vectors.json")); key = f"{config.EMBED_MODEL}:{config.EMBED_DIMENSIONS}"
with open(os.path.join(os.path.dirname(__file__), f"nr-{arm}.jsonl"), "w") as out:
    for split in ("dev", "val"):
        for i in load(f"eval/golden/{split}.jsonl", FinalItem):
            q = i.turns[-1]
            if not i.citations or f"{key}|{q}" not in cache: continue
            hits = retrieval.search(q, np.array(cache[f"{key}|{q}"]))
            out.write(json.dumps({"id": i.id, "group": split + i.group, "gold": [c.split("#")[0] for c in i.citations],
                                  "ranked": list(dict.fromkeys(h.citation for h in hits))}) + "\n")
