"""R105: our deterministic scores cross-checked with Ragas' ID-based metrics (no LLM, $0).

  python -m eval.ragas_check RUN.jsonl [RUN.jsonl ...]
  python -m eval.ragas_check test

Per answerable item with the right status, Ragas IDBasedContextPrecision and IDBasedContextRecall score two lists
against the gold пункт IDs: the 12 shown to the model (retrieval) and the cited IDs (answer). Citation F1 built from
Ragas' precision and recall must equal eval.score's F1 on the same items; a mismatch is printed and counted.
"""
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")

from ragas.dataset_schema import SingleTurnSample  # noqa: E402
from ragas.metrics import _IDBasedContextPrecision, _IDBasedContextRecall  # noqa: E402

from eval.models import RunRow, load  # noqa: E402
from eval.score import f1  # noqa: E402

SHOWN = 12
PRECISION, RECALL = _IDBasedContextPrecision(), _IDBasedContextRecall()


def base(ids: list[str]) -> list[str]:
    return list(dict.fromkeys(i.split("#")[0] for i in ids))


def ragas_pr(retrieved: list[str], gold: list[str]) -> tuple[float, float]:
    if not retrieved:
        return 0.0, 0.0
    s = SingleTurnSample(retrieved_context_ids=retrieved, reference_context_ids=gold)
    return PRECISION.single_turn_score(s), RECALL.single_turn_score(s)


def harmonic(p: float, r: float) -> float:
    return 2 * p * r / (p + r) if p and r else 0.0


def check(path: str) -> None:
    rows = [r for r in load(path, RunRow) if r.gold and r.status == r.expected_status]
    shown, cited, ours, mismatch = [], [], [], 0
    for r in rows:
        gold = base(r.gold)
        shown.append(ragas_pr(base(r.retrieved)[:SHOWN], gold))
        p, rec = ragas_pr(base(r.cited), gold)
        cited.append((p, rec, harmonic(p, rec)))
        ours.append(f1(gold, base(r.cited))[2])
        mismatch += abs(cited[-1][2] - ours[-1]) > 1e-9
    mean = lambda xs, i: float(np.mean([x[i] for x in xs]))
    print(f"{path}: {len(rows)} answerable items with the right status")
    print(f"  shown {SHOWN}  Ragas context precision {mean(shown, 0):.3f}  context recall {mean(shown, 1):.3f}")
    print(f"  cited     Ragas precision {mean(cited, 0):.3f}  recall {mean(cited, 1):.3f}  F1 {mean(cited, 2):.3f}"
          f" | eval.score F1 {np.mean(ours):.3f} | mismatches {mismatch}")


def test() -> None:
    p, r = ragas_pr(["a", "b", "c"], ["a", "d"])
    assert (round(p, 3), r) == (0.333, 0.5)
    assert abs(harmonic(p, r) - f1(["a", "d"], ["a", "b", "c"])[2]) < 1e-9
    assert ragas_pr([], ["a"]) == (0.0, 0.0) and base(["x#1", "x#2", "y"]) == ["x", "y"]
    print("ok")


if __name__ == "__main__":
    test() if sys.argv[1] == "test" else [check(p) for p in sys.argv[1:]]
