"""Where gold is lost: recall of gold пункты at each stage of a saved run, with clustered standard errors.

  python -m eval.stages GOLDEN.jsonl RUN.jsonl             pool, top and cited recall, and citation F1 of one run
  python -m eval.stages GOLDEN.jsonl RUN.jsonl BASE.jsonl  the same, plus the paired difference RUN - BASE

Free: reads saved rows only, no API call. Recall stages cover items with gold; F1 covers every item.
Runs saved before 15 Nov carry no pool trace, so their pool stage is skipped.
"""
import sys
from collections.abc import Callable

from eval.models import FinalItem, RunRow, load
from eval.score import _scores
from eval.stats import estimate, paired

STAGES: dict[str, Callable[[RunRow], list[str]]] = {
    "pool": lambda r: r.candidates,  # hybrid candidates the reranker chose from
    "top": lambda r: r.retrieved,  # пункты the answer step saw
    "cited": lambda r: r.cited,
}


def recall(gold: list[str], ids: list[str]) -> float:
    return len(set(gold) & set(ids)) / len(gold)


def stage_scores(rows: list[RunRow]) -> dict[str, dict[str, float]]:
    """stage -> item id -> score."""
    scores = {name: {r.id: recall(r.gold, ids(r)) for r in rows if r.gold} for name, ids in STAGES.items()}
    if not any(r.candidates for r in rows):
        del scores["pool"]
    return scores | {"f1": {r.id: _scores(r)[3] for r in rows}}


def report(golden: str, run: str, base: str | None = None) -> None:
    group = {i.id: i.group for i in load(golden, FinalItem)}
    scores = stage_scores(load(run, RunRow))
    base_scores = stage_scores(load(base, RunRow)) if base else {}
    for name, by_id in scores.items():
        ids = sorted(by_id)
        print(f"{name:<6}{estimate([by_id[i] for i in ids], [group[i] for i in ids])}")
        if name in base_scores:
            both = [i for i in ids if i in base_scores[name]]
            diff = paired([by_id[i] for i in both], [base_scores[name][i] for i in both], [group[i] for i in both])
            print(f"      vs base: {diff}")


if __name__ == "__main__":
    report(*sys.argv[1:])
