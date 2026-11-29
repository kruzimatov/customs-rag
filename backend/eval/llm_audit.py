"""Frozen, report-only LLM audit for RAG answers.

  python -m eval.llm_audit build LOCK.jsonl
  python -m eval.llm_audit dry LOCK.jsonl
  python -m eval.llm_audit run LOCK.jsonl OUT.jsonl [dev|val]
  python -m eval.llm_audit report LOCK.jsonl OUT.jsonl
  python -m eval.llm_audit test

This is an exploratory diagnostic. Deterministic provision citation F1 remains
the promotion metric. Build selects 30 dev and 20 val rows by group, excludes
currently repealed source acts, and stores all judge input with a SHA-256 hash.
"""
import hashlib
import os
import random
import sys
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import Field

from app import config
from eval import settings
from eval.models import FinalItem, RunRow, Status, Strict, dump, load

DEV_RUN = "eval/score-dev-e2-flash.jsonl"
VAL_RUN = "eval/score-val-e2-flash.jsonl"
DEV_GOLD = "eval/golden/dev.jsonl"
VAL_GOLD = "eval/golden/val.jsonl"
SEED = int(os.environ.get("LLM_AUDIT_SEED", "20261127"))
DEV_N = int(os.environ.get("LLM_AUDIT_DEV_N", "30"))
VAL_N = int(os.environ.get("LLM_AUDIT_VAL_N", "20"))
TEXT_CHARS = int(os.environ.get("LLM_AUDIT_TEXT_CHARS", "1600"))
OUT_TOKENS = int(os.environ.get("LLM_AUDIT_OUT_TOKENS", "400"))

# Live Lex header re-check, 27 Nov 2026. Only this act has confirmed
# document-level repeal evidence. Other broad text-scan candidates remain
# unknown because their repeal wording occurred inside a provision or annex.
REPEALED_ACTS = frozenset({"lex-5670118", "lex-6524632"})

AuditPhase = Literal["dev", "val"]
Support = Literal["supported", "partially_supported", "unsupported", "cannot_assess"]
Completeness = Literal["complete", "partial", "incomplete", "not_applicable", "cannot_assess"]
Alignment = Literal["agrees", "partially_agrees", "plausible_alternative", "conflicts", "cannot_assess"]


class Evidence(Strict):
    id: str
    path: str
    text: str
    cited: bool


class AuditLock(Strict):
    id: str
    phase: AuditPhase
    group: str
    type: str
    expected_status: Status
    question: str
    answer: str
    output_status: Status
    reference_answer: str
    cited: list[str]
    shown: list[str]
    evidence: list[Evidence]
    strata: list[str]
    prompt_sha256: str


class ClaimVerdict(Strict):
    claim: str
    support: Support
    supporting_ids: list[str] = []
    reason: str


class AuditVerdict(Strict):
    status_assessment: Status
    status_justified: bool
    claims: list[ClaimVerdict]
    completeness: Completeness
    reference_alignment: Alignment
    confidence: Literal["high", "medium", "low"]
    note: str


class AuditRow(AuditVerdict):
    id: str
    phase: AuditPhase
    prompt_sha256: str


PROMPT = """Ты проводишь исследовательский аудит ответа RAG-системы по праву Узбекистана. Это не юридическое заключение.
Используй только вопрос, ответ и приведённые фрагменты. Не считай ссылку верной только потому, что она указана.

Критическое правило: claims извлекай ТОЛЬКО из текста «Ответ системы». Не создавай claims из вопроса,
reference answer или фрагментов. Если ответ системы является только отказом, not_found или просьбой уточнить,
верни пустой список claims; оправданность отказа оцени отдельно через status_justified.

Верни JSON:
- status_assessment: answered, not_found или clarification_needed;
- status_justified: оправдан ли этот статус приведёнными фрагментами и вопросом;
- claims: только атомарные содержательные утверждения из ответа системы, для каждого support (supported, partially_supported, unsupported, cannot_assess), supporting_ids и краткая причина;
- completeness: complete, partial, incomplete, not_applicable или cannot_assess;
- reference_alignment: agrees, partially_agrees, plausible_alternative, conflicts или cannot_assess;
- confidence и note.

Для faithfulness оценивай только опору ответа на фрагменты. Для completeness оценивай все части вопроса. Reference answer является ориентиром, а не абсолютной истиной: допустима другая применимая норма. Не переноси его утверждения в claims."""


def act(ids: list[str]) -> set[str]:
    return {i.split("/")[0] for i in ids}


def strata(item: FinalItem, row: RunRow) -> list[str]:
    out = [f"type_{item.type}"]
    if item.type in "FG":
        out.append("status_edge")
    if len(act(item.citations)) > 1:
        out.append("multi_act")
    if len(item.citations) >= 3:
        out.append("many_citations")
    if row.status == item.expected_status and set(row.cited) == set(item.citations):
        out.append("exact_success")
    if row.status != item.expected_status or set(row.cited) != set(item.citations):
        out.append("f1_failure")
    return out


def choose(items: list[tuple[FinalItem, RunRow]], count: int, seed: int) -> list[tuple[FinalItem, RunRow]]:
    """Greedy group-aware coverage of edge statuses, multi-act, success and failure."""
    rng = random.Random(seed)
    pool = items[:]
    rng.shuffle(pool)
    wanted = {"status_edge", "multi_act", "many_citations", "exact_success", "f1_failure"}
    chosen: list[tuple[FinalItem, RunRow]] = []
    groups: set[str] = set()
    covered: Counter[str] = Counter()
    while pool and len(chosen) < count:
        eligible = [pair for pair in pool if pair[0].group not in groups]
        if not eligible:
            break
        best = max(eligible, key=lambda pair: sum(covered[s] == 0 for s in set(strata(*pair)) & wanted))
        pool.remove(best)
        chosen.append(best)
        groups.add(best[0].group)
        covered.update(strata(*best))
    return chosen


def evidence(ids: list[str], cited: set[str]) -> list[Evidence]:
    from app.retrieval import fetch_documents

    docs = {d.metadata["id"].split("#")[0]: d for d in fetch_documents(ids)}
    return [Evidence(id=i, path=docs[i].metadata["path"], text=docs[i].page_content[:TEXT_CHARS], cited=i in cited)
            for i in ids if i in docs]


def prompt(lock: AuditLock) -> str:
    sources = "\n\n".join(f"[{e.id}] {'ЦИТИРОВАН' if e.cited else 'ПОКАЗАН'}\n{e.path}\n{e.text}" for e in lock.evidence)
    return (f"Вопрос: {lock.question}\n\nСтатус системы: {lock.output_status}\nОтвет системы:\n{lock.answer}"
            f"\n\nReference answer:\n{lock.reference_answer}\n\nФрагменты:\n{sources}")


def build(path: str) -> None:
    selected: list[AuditLock] = []
    for phase, golden, run, count in (("dev", DEV_GOLD, DEV_RUN, DEV_N), ("val", VAL_GOLD, VAL_RUN, VAL_N)):
        rows = {r.id: r for r in load(run, RunRow)}
        eligible = [(i, rows[i.id]) for i in load(golden, FinalItem) if i.id in rows
                    and not (act(i.seed + i.citations + rows[i.id].retrieved + rows[i.id].cited) & REPEALED_ACTS)]
        for item, row in choose(eligible, count, SEED + (phase == "val")):
            ids = list(dict.fromkeys(row.retrieved[:config.TOP_K] + row.cited))
            provisional = AuditLock(id=item.id, phase=phase, group=item.group, type=item.type,
                                    expected_status=item.expected_status, question=row.question or item.turns[-1], answer=row.answer,
                                    output_status=row.status, reference_answer=item.reference_answer, cited=row.cited,
                                    shown=row.retrieved[:config.TOP_K], evidence=evidence(ids, set(row.cited)),
                                    strata=strata(item, row), prompt_sha256="")
            selected.append(provisional.model_copy(update={"prompt_sha256": hashlib.sha256((PROMPT + prompt(provisional)).encode()).hexdigest()}))
    if len({x.id for x in selected}) != len(selected):
        raise ValueError("audit sample duplicated an item across phases")
    dump(path, selected)
    print(f"wrote {len(selected)} rows: dev={sum(x.phase == 'dev' for x in selected)}, val={sum(x.phase == 'val' for x in selected)}")


def dry(path: str) -> None:
    import tiktoken

    rows = load(path, AuditLock)
    tokens = sum(len(tiktoken.get_encoding("o200k_base").encode(PROMPT + prompt(row))) for row in rows)
    price = (tokens * settings.CHAT_PRICE_INPUT + len(rows) * OUT_TOKENS * settings.CHAT_PRICE_OUTPUT) / 1e6
    print(f"{len(rows)} calls, {tokens} input tokens, at most {len(rows) * OUT_TOKENS} output tokens: about ${price:.2f}")


def run(lock_path: str, out: str, phase: AuditPhase) -> None:
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_openai import ChatOpenAI

    done = {r.id for r in load(out, AuditRow)} if Path(out).exists() else set()
    rows = [r for r in load(lock_path, AuditLock) if r.phase == phase and r.id not in done]
    judge = ChatOpenAI(model=config.CHAT_MODEL, temperature=0, timeout=config.CHAT_TIMEOUT).with_structured_output(AuditVerdict)
    for row in rows:
        verdict = judge.invoke([SystemMessage(PROMPT), HumanMessage(prompt(row))])
        dump(out, [AuditRow(id=row.id, phase=row.phase, prompt_sha256=row.prompt_sha256, **verdict.model_dump())], mode="a")


def report(lock_path: str, out: str) -> None:
    locks = {r.id: r for r in load(lock_path, AuditLock)}
    rows = load(out, AuditRow)
    for phase in ("dev", "val"):
        part = [r for r in rows if r.phase == phase]
        print(f"{phase} n={len(part)}")
        for field in ("status_justified", "completeness", "reference_alignment", "confidence"):
            print(f"  {field}: {dict(Counter(getattr(r, field) for r in part))}")
        unsupported = sum(v.support == "unsupported" for r in part for v in r.claims)
        claims = sum(len(r.claims) for r in part)
        print(f"  unsupported claims: {unsupported}/{claims}")
        assert all(locks[r.id].prompt_sha256 == r.prompt_sha256 for r in part)


def selftest() -> None:
    assert act(["lex-1/main/p-2", "lex-2/p-3"]) == {"lex-1", "lex-2"}
    item = FinalItem(id="x", type="F", persona="importer", turns=["q"], expected_status="not_found", reference_answer="r", citations=[],
                     seed=["lex-1/p"], group="g", provenance={"judge": "pass", "judge_failed": [], "reviewer": "keep", "reviewer_reason": ""})
    row = RunRow(id="x", type="F", expected_status="not_found", gold=[], status="answered", cited=[], retrieved=[], answer="a", seconds=0)
    assert "status_edge" in strata(item, row) and "f1_failure" in strata(item, row)
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    if cmd == "build":
        build(args[0])
    elif cmd == "dry":
        dry(args[0])
    elif cmd == "run":
        run(args[0], args[1], args[2] if len(args) > 2 else "dev")
    elif cmd == "report":
        report(args[0], args[1])
    elif cmd == "test":
        selftest()
    else:
        raise SystemExit(__doc__)
