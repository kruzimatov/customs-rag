"""R104: fixed-context files for the end-to-end HyDE check (dev, free; the paid run is eval.gemini_prompts run).

  python -m eval.hyde_fixed build RUN.jsonl [BASE.jsonl ARM.jsonl]

Rows are RUN's rows (same rewritten question, best_similarity for the gate) with `retrieved` replaced by the
embedding-2 top 12 of each arm, so eval.score's FixedContext shows Decide exactly those пункты. Questions whose two
top 12 are equal give identical prompts and hit the LLM cache in the second arm.
"""
import json
import sys

import numpy as np

from eval import hybrid_grid as hg  # first: sets the embedding-2 config before app modules load
from eval.hyde_e2 import OUT as HYDE
from eval.models import RunRow, dump, load
from eval.split_fill import vectors

BASE, ARM = "eval/fixed-dev-e2.jsonl", "eval/fixed-dev-e2-hyde.jsonl"


def build(run: str, base_out: str = BASE, arm_out: str = ARM) -> None:
    rows = [r for r in load(run, RunRow) if r.question]
    fake = json.loads(HYDE.read_text())
    todo = [r.question for r in rows if r.question not in fake]
    print(f"{len(rows)} rows; {len(todo)} rewritten questions have no made-up пункт yet")
    vec = vectors([r.question for r in rows] + [fake[r.question] for r in rows if r.question in fake])
    base, arm, same = [], [], 0
    for r in rows:
        v = vec[r.question]
        b = hg.ranked(r.question, v, hg.TODAY)[:12]
        if r.question in fake:
            h = vec[fake[r.question]]
            a = hg.ranked(r.question, (v / np.linalg.norm(v) + h / np.linalg.norm(h)) / 2, hg.TODAY)[:12]
        else:
            a = b
        same += a == b
        base.append(r.model_copy(update={"retrieved": b, "pieces": [], "candidates": b}))
        arm.append(r.model_copy(update={"retrieved": a, "pieces": [], "candidates": a}))
    dump(base_out, base)
    dump(arm_out, arm)
    print(f"wrote {base_out} and {arm_out}; identical top 12 in {same} of {len(rows)}")


if __name__ == "__main__":
    build(*sys.argv[2:])
