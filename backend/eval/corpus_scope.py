"""Report which golden rows remain answerable under the configured corpus scope.

Run: python -m eval.corpus_scope report RUN.jsonl GOLDEN.jsonl
     python -m eval.corpus_scope test

The report is offline: it reads a saved run and local document metadata only.
"""
import sys
from collections import Counter

from pydantic import BaseModel, ConfigDict

from app.db import pool
from eval.models import FinalItem, RunRow, load


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DocumentScope(Strict):
    lex_id: str
    status: str
    searchable: bool


class ScopedItem(Strict):
    id: str
    eligible: bool
    unavailable_acts: list[str]


def _lex(citation: str) -> str:
    return citation.split("/", 1)[0].removeprefix("lex-")


def scopes() -> dict[str, DocumentScope]:
    with pool.connection() as conn:
        rows = conn.execute("SELECT lex_id, status, searchable FROM documents").fetchall()
    return {lex: DocumentScope(lex_id=lex, status=status, searchable=searchable) for lex, status, searchable in rows}


def classify(items: list[FinalItem], documents: dict[str, DocumentScope]) -> list[ScopedItem]:
    out = []
    for item in items:
        acts = {_lex(citation) for citation in item.citations}
        unavailable = sorted(lex for lex in acts if lex not in documents or not documents[lex].searchable or documents[lex].status == "repealed")
        out.append(ScopedItem(id=item.id, eligible=not unavailable, unavailable_acts=unavailable))
    return out


def metrics(rows: list[RunRow]) -> tuple[float, float, float, float]:
    if not rows:
        return 0.0, 0.0, 0.0, 0.0
    values = []
    for row in rows:
        status = row.status == row.expected_status
        gold, cited = set(row.gold), set(row.cited)
        if not gold and not cited:
            precision = recall = 1.0
        else:
            precision = len(gold & cited) / len(cited) if cited else 0.0
            recall = len(gold & cited) / len(gold) if gold else 1.0
        f1 = 2 * precision * recall / (precision + recall) if precision and recall else 0.0
        values.append((status, precision if status else 0.0, recall if status else 0.0, f1 if status else 0.0))
    return tuple(sum(v[n] for v in values) / len(values) for n in range(4))


def report(run_path: str, golden_path: str) -> None:
    items = load(golden_path, FinalItem)
    scoped = {row.id: row for row in classify(items, scopes())}
    run = [row for row in load(run_path, RunRow) if row.id in scoped]
    eligible = [row for row in run if scoped[row.id].eligible]
    gaps = [row for row in scoped.values() if not row.eligible]
    print(f"scope: {len(eligible)}/{len(run)} run rows eligible; corpus gaps {len(gaps)}/{len(scoped)} golden rows")
    for name, rows in (("historical-v1.0", run), ("eligible-corpus", eligible)):
        status, precision, recall, f1 = metrics(rows)
        print(f"{name:<18} n={len(rows):3} status={status:.3f} P={precision:.3f} R={recall:.3f} F1={f1:.3f}")
    by_act = Counter(act for row in gaps for act in row.unavailable_acts)
    print("corpus-gap acts: " + (", ".join(f"lex-{act} ({n})" for act, n in sorted(by_act.items())) or "none"))


def selftest() -> None:
    item = lambda item_id, citations: FinalItem(id=item_id, type="A", persona="importer", turns=["q"], expected_status="answered",
                                                 reference_answer="a", citations=citations, seed=["lex-1/p-1"], group="g",
                                                 provenance={"judge": "pass", "judge_failed": [], "reviewer": "keep", "reviewer_reason": ""})
    documents = {"1": DocumentScope(lex_id="1", status="in_force", searchable=True),
                 "2": DocumentScope(lex_id="2", status="repealed", searchable=True),
                 "3": DocumentScope(lex_id="3", status="in_force", searchable=False)}
    rows = classify([item("a", ["lex-1/p-1"]), item("b", ["lex-2/p-1"]), item("c", ["lex-3/p-1"])], documents)
    assert [row.eligible for row in rows] == [True, False, False]
    assert rows[1].unavailable_acts == ["2"] and rows[2].unavailable_acts == ["3"]
    print("ok")


if __name__ == "__main__":
    {"report": report, "test": lambda: selftest()}[sys.argv[1]](*sys.argv[2:])
