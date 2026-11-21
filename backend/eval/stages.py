"""Where gold is lost: recall of gold пункты at each stage of a saved run, with clustered standard errors.

  python -m eval.stages GOLDEN.jsonl RUN.jsonl             pool, top, picked and cited recall, wrong status, and citation F1 of one run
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
    "picked": lambda r: r.selected,  # пункты the decide step named (DECIDE=1 runs)
    "cited": lambda r: r.cited,
}


def recall(gold: list[str], ids: list[str]) -> float:
    return len(set(gold) & set(ids)) / len(gold)


def stage_scores(rows: list[RunRow]) -> dict[str, dict[str, float]]:
    """stage -> item id -> score."""
    scores = {name: {r.id: recall(r.gold, ids(r)) for r in rows if r.gold} for name, ids in STAGES.items()}
    for name, trace in (("pool", "candidates"), ("picked", "selected")):  # older runs carry no such trace
        if not any(getattr(r, trace) for r in rows):
            del scores[name]
    return scores | {"f1": {r.id: _scores(r)[3] for r in rows}}


def noise(rows: list[RunRow], name: str) -> float:
    """Non-gold пункты per item at a stage: what the next stage has to skip."""
    have = [r for r in rows if r.gold]
    return sum(len(set(STAGES[name](r)) - set(r.gold)) for r in have) / len(have)


def multi_act(row: RunRow) -> bool:
    return len({g.split("/")[0] for g in row.gold}) > 1


def status_flips(rows: list[RunRow], base: list[RunRow]) -> dict[str, int]:
    """Both directions of a status change on the same items: right in base and wrong now, and the reverse."""
    old = {r.id: r.status == r.expected_status for r in base}
    now = {r.id: r.status == r.expected_status for r in rows if r.id in old}
    return {"broke": sum(old[i] and not ok for i, ok in now.items()), "fixed": sum(ok and not old[i] for i, ok in now.items())}


def wrong_status(rows: list[RunRow]) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in rows:
        if r.status != r.expected_status:
            key = f"{r.expected_status}->{r.status}"
            out[key] = out.get(key, 0) + 1
    return out


def report(golden: str, run: str, base: str | None = None) -> None:
    group = {i.id: i.group for i in load(golden, FinalItem)}
    rows, base_rows = load(run, RunRow), load(base, RunRow) if base else []
    scores = stage_scores(rows)
    base_scores = stage_scores(base_rows) if base else {}
    multi = {r.id: multi_act(r) for r in rows if r.gold}
    for name, by_id in scores.items():
        ids = sorted(by_id)
        print(f"{name:<7}{estimate([by_id[i] for i in ids], [group[i] for i in ids])}"
              + (f"  non-gold per item {noise(rows, name):.1f}" if name in STAGES else ""))
        if name in STAGES:
            for label, want in (("1 act", False), ("2+ acts", True)):
                part = [i for i in ids if multi[i] == want]
                print(f"   {label:<8}{estimate([by_id[i] for i in part], [group[i] for i in part])}")
        if name in base_scores:
            both = [i for i in ids if i in base_scores[name]]
            diff = paired([by_id[i] for i in both], [base_scores[name][i] for i in both], [group[i] for i in both])
            print(f"      vs base: {diff}")
    print(f"wrong status: {wrong_status(rows)}")
    if base:
        print(f"base wrong status: {wrong_status(base_rows)}\nstatus vs base: {status_flips(rows, base_rows)}")


if __name__ == "__main__":
    report(*sys.argv[1:])
