"""Read-only bottleneck diagnostic and blinded gold-audit packet.

  python -m eval.gold_audit diagnose RUN.jsonl OUT.csv
  python -m eval.gold_audit packet DEV_RUN.jsonl VAL_RUN.jsonl OUT.csv [PER_SPLIT]
  python -m eval.gold_audit frontier RUN.jsonl OUT.jsonl
  python -m eval.gold_audit policy RUN.jsonl OUT.jsonl
  python -m eval.gold_audit test

No API calls. `diagnose` reads saved runs only. `packet` additionally reads the local chunks table,
but hides gold IDs, gold status and reference answers from the reviewer. It never edits golden data.
"""
import csv
import hashlib
import json
import random
import sys
import zlib
from collections import Counter
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict

from eval.models import Equivalent, FinalItem, RunRow, dump, load
from eval.stats import paired


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DiagnosticRow(Strict):
    id: str
    group: str
    type: str
    expected_status: str
    observed_status: str
    multi_act: bool
    status_wrong: bool
    gold_count: int
    gold_not_shown: int
    shown_not_selected: int
    selected_not_cited: int


class AuditRow(Strict):
    audit_id: str
    split: str
    type: str
    question: str
    evidence: str
    reviewer_status: str = ""
    reviewer_citations: str = ""
    reviewer_notes: str = ""


class FrontierRow(Strict):
    """One label-aware oracle exchange. Never a deployable policy."""
    id: str
    group: str
    gold_acts: int
    top12: list[str]
    candidate: str | None = None
    candidate_rank: int | None = None
    evicted: str | None = None
    top12_matches_reconstruction: bool
    gold_recall_before: float
    gold_recall_after: float
    complete_acts_before: float
    complete_acts_after: float


class PolicyRow(Strict):
    """R114's label-free, one-for-one absent-act exchange simulation."""
    id: str
    group: str
    top12: list[str]
    candidate: str | None = None
    candidate_rank: int | None = None
    evicted: str | None = None
    evicted_gold: bool
    gold_recall_before: float
    gold_recall_after: float
    complete_acts_before: float
    complete_acts_after: float


DEV_GOLDEN = "eval/golden/dev.jsonl"
VAL_GOLDEN = "eval/golden/val.jsonl"


def csv_rows(path: str, rows: list[Strict]) -> None:
    fields = list(type(rows[0]).model_fields) if rows else []
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(row.model_dump() for row in rows)


def citation_set(ids: list[str]) -> set[str]:
    return {i.split("#")[0] for i in ids}


def act(citation: str) -> str:
    return citation.split("/")[0]


def complete_act_coverage(gold: set[str], context: list[str]) -> float:
    """Share of required gold acts with at least one required provision in context."""
    required = {act(c) for c in gold}
    covered = {act(c) for c in gold & set(context)}
    return len(covered) / len(required) if required else 0.0


def diagnostic_rows(golden: str, run: str) -> list[DiagnosticRow]:
    groups = {item.id: item.group for item in load(golden, FinalItem)}
    rows: list[DiagnosticRow] = []
    for item in load(run, RunRow):
        gold, shown = set(item.gold), citation_set(item.retrieved)
        selected, cited = citation_set(item.selected), citation_set(item.cited)
        rows.append(DiagnosticRow(
            id=item.id, group=groups[item.id], type=item.type, expected_status=item.expected_status,
            observed_status=item.status, multi_act=len({x.split("/")[0] for x in gold}) > 1,
            status_wrong=item.status != item.expected_status, gold_count=len(gold),
            gold_not_shown=len(gold - shown), shown_not_selected=len(gold & shown - selected),
            selected_not_cited=len(gold & selected - cited),
        ))
    return rows


def diagnose(run: str, out: str) -> None:
    rows = diagnostic_rows(DEV_GOLDEN, run)
    csv_rows(out, rows)
    answered = [r for r in rows if r.gold_count]
    print(f"{len(rows)} rows, {len(answered)} with citation gold")
    for name in ("status_wrong", "gold_not_shown", "shown_not_selected", "selected_not_cited"):
        print(f"{name}: {sum(getattr(r, name) for r in rows)}")
    for label, part in (("single-act", [r for r in answered if not r.multi_act]),
                        ("multi-act", [r for r in answered if r.multi_act])):
        print(f"{label}: n={len(part)} not_shown={sum(r.gold_not_shown for r in part)} "
              f"not_selected={sum(r.shown_not_selected for r in part)} "
              f"not_cited={sum(r.selected_not_cited for r in part)}")


def equivalents(split: str) -> dict[str, list[str]]:
    path = Path(f"eval/golden/equivalents-{split}.jsonl")
    if not path.exists():
        return {}
    out: dict[str, list[str]] = {}
    for row in load(path, Equivalent):
        if row.label in {"same", "extra-valid"}:
            out.setdefault(row.item, []).append(row.cited)
    return out


def priority(row: DiagnosticRow, has_equivalent: bool) -> tuple[int, int, str]:
    loss = row.gold_not_shown + row.shown_not_selected + row.selected_not_cited
    return (int(row.status_wrong) * 8 + int(has_equivalent) * 4 + loss * 2 + int(row.multi_act), loss, row.id)


def choose(split: str, golden: str, run: str, limit: int) -> list[tuple[FinalItem, RunRow, DiagnosticRow, list[str]]]:
    items = {item.id: item for item in load(golden, FinalItem)}
    traces = {row.id: row for row in load(run, RunRow)}
    diagnostic = {row.id: row for row in diagnostic_rows(golden, run)}
    extra = equivalents(split)
    candidates = [(items[item_id], traces[item_id], diagnostic[item_id], extra.get(item_id, []))
                  for item_id in items if item_id in traces]
    candidates.sort(key=lambda x: priority(x[2], bool(x[3])), reverse=True)
    selected: list[tuple[FinalItem, RunRow, DiagnosticRow, list[str]]] = []
    seen: set[tuple[str, bool]] = set()
    for row in candidates:
        key = (row[0].type, row[2].multi_act)
        if key not in seen:
            selected.append(row)
            seen.add(key)
        if len(selected) == min(limit, len(candidates)):
            return selected
    for row in candidates:
        if row not in selected:
            selected.append(row)
        if len(selected) == min(limit, len(candidates)):
            return selected
    return selected


def evidence_text(ids: list[str], item_id: str) -> str:
    from app.retrieval import fetch_documents

    shuffled = list(dict.fromkeys(ids))
    random.Random(int(hashlib.sha256(item_id.encode()).hexdigest(), 16)).shuffle(shuffled)
    docs = fetch_documents(shuffled)
    return "\n\n".join(f"[{doc.metadata['id']}] {doc.metadata['path']}\n{doc.page_content}" for doc in docs)


def audit_rows(split: str, golden: str, run: str, limit: int) -> list[AuditRow]:
    rows: list[AuditRow] = []
    for item, trace, _, extra in choose(split, golden, run, limit):
        evidence = list(trace.retrieved) + list(trace.cited) + list(item.citations) + extra
        rows.append(AuditRow(
            audit_id=f"{split}-{len(rows) + 1:02}", split=split, type=item.type,
            question="\n".join(item.turns), evidence=evidence_text(evidence, item.id),
        ))
    return rows


def packet(dev_run: str, val_run: str, out: str, per_split: int = 15) -> None:
    rows = audit_rows("dev", DEV_GOLDEN, dev_run, per_split) + audit_rows("val", VAL_GOLDEN, val_run, per_split)
    csv_rows(out, rows)
    print(f"wrote {len(rows)} blinded rows to {out}; types {dict(Counter(r.type for r in rows))}")


def mix_vectors(question: str, made_up: str, cache: dict[str, list[float]], key: str):
    import numpy as np

    missing = [text for text in (question, made_up) if f"{key}|{text}" not in cache]
    if missing:
        raise RuntimeError(f"missing cached embedding-2 vectors for {len(missing)} texts; no embedding call is allowed")
    base, hyde = (np.array(cache[f"{key}|{text}"]) for text in (question, made_up))
    return (base / np.linalg.norm(base) + hyde / np.linalg.norm(hyde)) / 2


def frontier(run: str, out: str) -> None:
    """R113 oracle: bounded rank-13-to-30 gold exchange against saved R104 HyDE top 12.

    The candidate and eviction both use gold, so this reports headroom only. Any future deployable rule must be
    label-free and independently pass zero shown-gold evictions before it is tested end to end.
    """
    from eval import hybrid_grid as hg

    hyde = json.loads(Path("eval/hyde-flash.json").read_text())
    cache = json.loads(Path(hg.VECTORS).read_text())
    items = {item.id: item for item in load(DEV_GOLDEN, FinalItem)}
    rows: list[FrontierRow] = []
    for trace in load(run, RunRow):
        item = items[trace.id]
        gold = set(item.citations)
        if len({act(c) for c in gold}) < 2 or not trace.question or trace.question not in hyde:
            continue
        ranked = hg.ranked(trace.question, mix_vectors(trace.question, hyde[trace.question], cache, hg.KEY), hg.TODAY)
        top12 = citation_set(trace.retrieved)
        frontier = ranked[12:30]
        candidates = [c for c in frontier if c in gold and c not in top12 and act(c) not in {act(x) for x in top12}]
        evictions = [c for c in reversed(trace.retrieved) if c not in gold]
        candidate, evicted = (candidates[0], evictions[0]) if candidates and evictions else (None, None)
        exchanged = [candidate if c == evicted else c for c in trace.retrieved] if candidate and evicted else trace.retrieved
        rows.append(FrontierRow(
            id=item.id, group=item.group, gold_acts=len({act(c) for c in gold}), top12=trace.retrieved,
            candidate=candidate, candidate_rank=ranked.index(candidate) + 1 if candidate else None, evicted=evicted,
            top12_matches_reconstruction=ranked[:12] == trace.retrieved,
            gold_recall_before=len(gold & set(trace.retrieved)) / len(gold),
            gold_recall_after=len(gold & set(exchanged)) / len(gold),
            complete_acts_before=complete_act_coverage(gold, trace.retrieved),
            complete_acts_after=complete_act_coverage(gold, exchanged),
        ))
    dump(out, rows)
    eligible = [r for r in rows if r.candidate]
    groups = [r.group for r in rows]
    d_recall = paired([r.gold_recall_after for r in rows], [r.gold_recall_before for r in rows], groups)
    d_acts = paired([r.complete_acts_after for r in rows], [r.complete_acts_before for r in rows], groups)
    half = [zlib.crc32(r.group.encode()) % 2 for r in rows]
    halves = [np.mean([r.complete_acts_after - r.complete_acts_before for r, h in zip(rows, half) if h == side]) for side in (0, 1)]
    print(f"multi-act n={len(rows)}; eligible exchanges={len(eligible)}; reconstructed top12 matches "
          f"{sum(r.top12_matches_reconstruction for r in rows)}/{len(rows)}")
    print(f"oracle gold recall {d_recall.mean:+.3f} (CI {d_recall.ci[0]:+.3f} to {d_recall.ci[1]:+.3f})")
    print(f"oracle complete-act coverage {d_acts.mean:+.3f} (CI {d_acts.ci[0]:+.3f} to {d_acts.ci[1]:+.3f}); "
          f"halves {halves[0]:+.3f} {halves[1]:+.3f}")


def policy_exchange(top12: list[str], ranked: list[str]) -> tuple[str | None, str | None]:
    """Label-free R114 rule: introduce one absent act only by removing a duplicate-act provision."""
    acts = Counter(act(c) for c in top12)
    candidate = next((c for c in ranked[12:30] if act(c) not in acts), None)
    evicted = next((c for c in reversed(top12) if acts[act(c)] > 1), None)
    return (candidate, evicted) if candidate and evicted else (None, None)


def policy(run: str, out: str) -> None:
    """R114, dev only. Registered rule: positive complete-act CI and halves, no recall loss, zero gold evictions."""
    from eval import hybrid_grid as hg

    hyde = json.loads(Path("eval/hyde-flash.json").read_text())
    cache = json.loads(Path(hg.VECTORS).read_text())
    items = {item.id: item for item in load(DEV_GOLDEN, FinalItem)}
    rows: list[PolicyRow] = []
    for trace in load(run, RunRow):
        item = items[trace.id]
        gold = set(item.citations)
        if len({act(c) for c in gold}) < 2 or not trace.question or trace.question not in hyde:
            continue
        ranked = hg.ranked(trace.question, mix_vectors(trace.question, hyde[trace.question], cache, hg.KEY), hg.TODAY)
        candidate, evicted = policy_exchange(trace.retrieved, ranked)
        exchanged = [candidate if c == evicted else c for c in trace.retrieved] if candidate and evicted else trace.retrieved
        rows.append(PolicyRow(
            id=item.id, group=item.group, top12=trace.retrieved, candidate=candidate,
            candidate_rank=ranked.index(candidate) + 1 if candidate else None, evicted=evicted,
            evicted_gold=bool(evicted in gold), gold_recall_before=len(gold & set(trace.retrieved)) / len(gold),
            gold_recall_after=len(gold & set(exchanged)) / len(gold),
            complete_acts_before=complete_act_coverage(gold, trace.retrieved),
            complete_acts_after=complete_act_coverage(gold, exchanged),
        ))
    dump(out, rows)
    d_recall = paired([r.gold_recall_after for r in rows], [r.gold_recall_before for r in rows], [r.group for r in rows])
    d_acts = paired([r.complete_acts_after for r in rows], [r.complete_acts_before for r in rows], [r.group for r in rows])
    half = [zlib.crc32(r.group.encode()) % 2 for r in rows]
    halves = [np.mean([r.complete_acts_after - r.complete_acts_before for r, h in zip(rows, half) if h == side]) for side in (0, 1)]
    print(f"multi-act n={len(rows)}; policy exchanges={sum(r.candidate is not None for r in rows)}; "
          f"gold evictions={sum(r.evicted_gold for r in rows)}")
    print(f"policy gold recall {d_recall.mean:+.3f} (CI {d_recall.ci[0]:+.3f} to {d_recall.ci[1]:+.3f})")
    print(f"policy complete-act coverage {d_acts.mean:+.3f} (CI {d_acts.ci[0]:+.3f} to {d_acts.ci[1]:+.3f}); "
          f"halves {halves[0]:+.3f} {halves[1]:+.3f}")


def test() -> None:
    row = DiagnosticRow(id="x", group="g", type="B", expected_status="answered", observed_status="answered",
                        multi_act=False, status_wrong=False, gold_count=1, gold_not_shown=0,
                        shown_not_selected=0, selected_not_cited=0)
    assert priority(row, False)[0] == 0 and citation_set(["a#2", "b"]) == {"a", "b"}
    assert complete_act_coverage({"a/1", "b/1"}, ["a/1", "c/1"]) == 0.5
    top = ["a/1", "a/2"] + [f"b/{n}" for n in range(1, 11)]
    assert policy_exchange(top, top + ["c/1"]) == ("c/1", "b/10")
    print("ok")


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "diagnose":
        diagnose(sys.argv[2], sys.argv[3])
    elif command == "packet":
        packet(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 15)
    elif command == "frontier":
        frontier(sys.argv[2], sys.argv[3])
    elif command == "policy":
        policy(sys.argv[2], sys.argv[3])
    elif command == "test":
        test()
    else:
        raise SystemExit("use diagnose, packet, frontier, policy or test")
