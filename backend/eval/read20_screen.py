"""R87: does flash use пункты 13 to 15? Decide-only screen, 12 vs 15 shown (Google, about $0.50; no OpenAI).

  python -m eval.read20_screen run OUT.jsonl     resumes from OUT
  python -m eval.read20_screen report OUT.jsonl

Search: embedding-2 hybrid on the saved gpt-4.1-mini rewrite (R84 baseline), no reranker. Decide: ANSWER_MODEL (flash)
with the R79 tuned prompt. Sets: every dev item whose ranks 13 to 15 hold gold not in the first 12 (gain), plus 20 other
dev items drawn with seed 85 (control). R86: on multi-act questions the missing act mostly ranks 13 to 30.
Keep rule, set before the run (R71's screen rule): on the gain set flash picks at least half of the added gold; gold
picked with 12 drops by at most 3% over both sets; non-gold picks rise by at most 0.5 per question; wrong statuses on the
control set rise by at most 2. Pass: one end-to-end dev run with 15 shown. Fail: the answer step stays at 12.
"""
import json
import random
import sys
from pathlib import Path

from eval import hybrid_grid as hg
from eval.models import FinalItem, load

RUN = "eval/score-dev-decide-strict-mini.jsonl"
ARMS, SEED, CONTROL = (12, 15), 85, 20  # owner chose 15 on 26 Nov (was 20)


def status(update: dict) -> str:
    return "clarification_needed" if update.get("clarification") else "answered" if update["selected"] else "not_found"


def sets() -> list[tuple[str, FinalItem, list[str]]]:
    import numpy as np

    hg.use_rewrites(RUN)
    cache = json.load(open(hg.VECTORS))
    gain, rest = [], []
    for i in load("eval/golden/dev.jsonl", FinalItem):
        if not hg.text(i):
            continue
        ranked = hg.ranked(hg.text(i), np.array(cache[f"{hg.KEY}|{hg.text(i)}"]), hg.TODAY)[:ARMS[1]]
        gold = {c.split("#")[0] for c in i.citations}
        (gain if gold & set(ranked[12:]) - set(ranked[:12]) else rest).append((i, ranked))
    control = random.Random(SEED).sample(rest, CONTROL)
    return [("gain", i, r) for i, r in gain] + [("control", i, r) for i, r in control]


def run(out: str) -> None:
    from app import graph
    from app.retrieval import fetch_documents
    from eval import gemini_prompts

    gemini_prompts.apply()
    done = {(r["id"], r["k"]) for r in map(json.loads, open(out))} if Path(out).exists() else set()
    with open(out, "a", encoding="utf-8") as f:
        for name, item, ranked in sets():
            for k in ARMS:
                if (item.id, k) in done:
                    continue
                docs = fetch_documents(ranked[:k])
                u = graph.decide({"docs": docs, "question": hg.text(item)})
                f.write(json.dumps({"id": item.id, "set": name, "k": k, "expected": item.expected_status,
                                    "gold": item.citations, "shown": ranked[:k], "selected": u["selected"],
                                    "status": status(u)}, ensure_ascii=False) + "\n")
                f.flush()


def report(out: str) -> None:
    rows = [json.loads(l) for l in open(out)]
    by = {(r["id"], r["k"]): r for r in rows}
    ids = sorted({r["id"] for r in rows if (r["id"], 12) in by and (r["id"], ARMS[1]) in by})
    gold = lambda r: {c.split("#")[0] for c in r["gold"]}
    added = picked_added = kept12 = picked12 = 0
    for i in ids:
        a, b = by[i, 12], by[i, ARMS[1]]
        new = (gold(b) & set(b["shown"])) - set(a["shown"])
        added += len(new)
        picked_added += len(new & set(b["selected"]))
        p12 = gold(a) & set(a["selected"])
        picked12 += len(p12)
        kept12 += len(p12 & set(b["selected"]))
    nongold = {k: sum(len(set(by[i, k]["selected"]) - gold(by[i, k])) for i in ids) / len(ids) for k in ARMS}
    control = [i for i in ids if by[i, 12]["set"] == "control"]
    wrong = {k: sum(by[i, k]["status"] != by[i, k]["expected"] for i in control) for k in ARMS}
    print(f"{len(ids)} items ({len(ids) - len(control)} gain, {len(control)} control)")
    print(f"added gold picked: {picked_added} of {added} ({picked_added / max(added, 1):.0%}; rule: at least 50%)")
    print(f"gold picked with 12, still picked with {ARMS[1]}: {kept12} of {picked12} (drop {1 - kept12 / max(picked12, 1):.1%}; rule: at most 3%)")
    print(f"non-gold picks per item: 12 {nongold[12]:.2f}, {ARMS[1]} {nongold[ARMS[1]]:.2f} (rise {nongold[ARMS[1]] - nongold[12]:+.2f}; rule: at most +0.5)")
    print(f"wrong status on control: 12 {wrong[12]}, {ARMS[1]} {wrong[ARMS[1]]} (rule: rise at most 2)")


if __name__ == "__main__":
    {"run": run, "report": report}[sys.argv[1]](sys.argv[2])
