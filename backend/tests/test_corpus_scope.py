from eval.corpus_scope import DocumentScope, classify
from eval.models import FinalItem


def item(item_id: str, citations: list[str]) -> FinalItem:
    return FinalItem(id=item_id, type="A", persona="importer", turns=["q"], expected_status="answered", reference_answer="a",
                     citations=citations, seed=["lex-1/p-1"], group="g",
                     provenance={"judge": "pass", "judge_failed": [], "reviewer": "keep", "reviewer_reason": ""})


def test_scope_marks_repealed_and_research_only_evidence_ineligible():
    documents = {"1": DocumentScope(lex_id="1", status="in_force", searchable=True),
                 "2": DocumentScope(lex_id="2", status="repealed", searchable=True),
                 "3": DocumentScope(lex_id="3", status="in_force", searchable=False)}
    rows = classify([item("a", ["lex-1/p-1"]), item("b", ["lex-2/p-1"]), item("c", ["lex-3/p-1"])], documents)
    assert [(row.eligible, row.unavailable_acts) for row in rows] == [(True, []), (False, ["2"]), (False, ["3"])]
