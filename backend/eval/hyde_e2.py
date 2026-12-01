"""R98: HyDE rerun on the embedding-2 rewrite search, no reranker (dev, search only; flash writes 176 short пункты).

  python -m eval.hyde_e2 dev|val RUN.jsonl

R33 (OpenAI search + cross-encoder): mix of question and made-up пункт vectors, top 30 +0.019 (CI low +0.0003),
dropped by owner decision. Same prompt (eval/prompts.HYDE, no examples, no golden details). Keyword side keeps the
question; vector side gets the made-up пункт (hyde) or the normalised mean of both vectors (mix).
Keep rule, set before the run: gold@12 gain over today with paired CI above 0 and mean > 0 in both dev halves.
"""
import json
import os
import sys
import zlib
from pathlib import Path

import numpy as np

from eval import hybrid_grid as hg  # first: sets the embedding-2 config before app modules load
from eval.models import FinalItem, load
from eval.prompts import HYDE
from eval.split_fill import act, vectors
from eval.stats import paired

WRITER = os.environ.get("HYDE_WRITER", "flash")  # R103: "mini" = gpt-4.1-mini (the rewrite model) writes the пункт
OUT = Path(f"eval/hyde-{WRITER}.json")  # made-up пункты per writer, keyed by question
MODEL = {"flash": "gemini-3.8-flash", "mini": "gpt-4.1-mini"}[WRITER]


def written(questions: list[str]) -> dict[str, str]:
    """Made-up пункт per question, cached in OUT so reruns are free."""
    from openai import OpenAI

    done = json.loads(OUT.read_text()) if OUT.exists() else {}
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"], timeout=60) if WRITER == "mini" else \
        OpenAI(api_key=os.environ["GEMINI_API_KEY"], timeout=60, base_url="https://generativelanguage.googleapis.com/v1beta/openai/")
    for q in [q for q in questions if q not in done]:
        r = client.chat.completions.create(model=MODEL, temperature=0,
                                           messages=[{"role": "system", "content": HYDE}, {"role": "user", "content": q}])
        done[q] = r.choices[0].message.content.strip()
        OUT.write_text(json.dumps(done, ensure_ascii=False, indent=0))
    return done


def rrf(*lists: list[str], k: int = 60) -> list[str]:
    """Mentor 26 Nov: question and made-up пункт searched apart, ranked lists fused (keyword side is in both)."""
    score: dict[str, float] = {}
    for r in lists:
        for n, c in enumerate(r):
            score[c] = score.get(c, 0) + 1 / (k + n + 1)
    return sorted(score, key=score.get, reverse=True)


def check(split: str, run: str) -> None:
    hg.use_rewrites(run)
    items = [i for i in load(f"eval/golden/{split}.jsonl", FinalItem) if i.citations and hg.text(i)]
    fake = written([hg.text(i) for i in items])
    vec = vectors([hg.text(i) for i in items] + [fake[hg.text(i)] for i in items])
    rows = []
    for i in items:
        q = hg.text(i)
        v, h = vec[q], vec[fake[q]]
        mix = (v / np.linalg.norm(v) + h / np.linalg.norm(h)) / 2
        gold = {g.split("#")[0] for g in i.citations}
        share = lambda r, k=12: len(gold & set(r[:k])) / len(gold)
        lists = {a: hg.ranked(q, x, hg.TODAY) for a, x in (("base", v), ("hyde", h), ("mix", mix))}
        lists["sep"] = rrf(lists["base"], lists["hyde"])
        rows.append({"group": i.group, "multi": len({act(g) for g in gold}) > 1,
                     **{a: (share(r), share(r, 30)) for a, r in lists.items()}})
    groups = [x["group"] for x in rows]
    half = [zlib.crc32(g.encode()) % 2 for g in groups]
    m = [x for x in rows if x["multi"]]
    print(f"{split} n={len(rows)}; base @12 {np.mean([x['base'][0] for x in rows]):.3f} @30 {np.mean([x['base'][1] for x in rows]):.3f}")
    for a in ("hyde", "mix", "sep"):
        d = paired([x[a][0] for x in rows], [x["base"][0] for x in rows], groups)
        dm = paired([x[a][0] for x in m], [x["base"][0] for x in m], [x["group"] for x in m])
        h = [np.mean([x[a][0] - x["base"][0] for x, k in zip(rows, half) if k == s]) for s in (0, 1)]
        print(f"{a}: @12 {np.mean([x[a][0] for x in rows]):.3f} {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f})"
              f" halves {h[0]:+.3f} {h[1]:+.3f} | multi-act {dm.mean:+.3f} (CI {dm.ci[0]:+.3f} to {dm.ci[1]:+.3f})"
              f" | single {np.mean([x[a][0] - x['base'][0] for x in rows if not x['multi']]):+.3f}"
              f" | @30 {np.mean([x[a][1] for x in rows]):.3f}")


if __name__ == "__main__":
    check(sys.argv[1], sys.argv[2])
