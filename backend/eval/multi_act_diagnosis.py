"""Dev-only, read-only diagnosis of missing acts in a frozen rank file.

Run: python -m eval.multi_act_diagnosis eval/rank-dev-r133-baseline.jsonl REPORT.json
"""
import argparse
from collections import Counter

from pydantic import BaseModel, ConfigDict

from eval.act_quota import RankRow, multi
from eval.models import load


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MissingAct(Strict):
    item: str
    group: str
    type: str
    act: str
    first_rank: int | None
    bucket: str
    top12_acts: list[str]


class Diagnosis(Strict):
    ranked_items: int
    multi_act_items: int
    gold_act_requirements: int
    missing_top12: int
    missing_top30: int
    first_rank_13_30: int
    first_rank_31_plus: int
    absent_ranked_pool: int
    slot_taking_acts: list[tuple[str, int]]
    missing: list[MissingAct]


def act(citation: str) -> str:
    return citation.split("/", 1)[0].removeprefix("lex-")


def first_rank(row: RankRow, lex_id: str) -> int | None:
    return next((index + 1 for index, item in enumerate(row.ranked) if item.lex_id == lex_id), None)


def bucket(rank: int | None) -> str:
    if rank is None:
        return "absent"
    if rank <= 30:
        return "13_30"
    return "31_plus"


def diagnose(rows: list[RankRow]) -> Diagnosis:
    multi_rows = [row for row in rows if multi(row)]
    requirements = [(row, gold_act) for row in multi_rows for gold_act in {act(c) for c in row.gold}]
    missing = [
        MissingAct(
            item=row.id,
            group=row.group,
            type=row.type,
            act=gold_act,
            first_rank=rank,
            bucket=bucket(rank),
            top12_acts=list(dict.fromkeys(item.lex_id for item in row.ranked[:12])),
        )
        for row, gold_act in requirements
        if (rank := first_rank(row, gold_act)) is None or rank > 12
    ]
    slots = Counter(
        shown.lex_id
        for miss in missing
        for row in multi_rows
        if row.id == miss.item
        for shown in row.ranked[:12]
        if shown.lex_id != miss.act
    )
    return Diagnosis(
        ranked_items=len(rows),
        multi_act_items=len(multi_rows),
        gold_act_requirements=len(requirements),
        missing_top12=len(missing),
        missing_top30=sum(miss.first_rank is None or miss.first_rank > 30 for miss in missing),
        first_rank_13_30=sum(miss.bucket == "13_30" for miss in missing),
        first_rank_31_plus=sum(miss.bucket == "31_plus" for miss in missing),
        absent_ranked_pool=sum(miss.bucket == "absent" for miss in missing),
        slot_taking_acts=slots.most_common(),
        missing=missing,
    )


def report(diagnosis: Diagnosis) -> str:
    lines = [
        "# Multi-act retrieval diagnosis",
        "",
        f"- Ranked dev items: {diagnosis.ranked_items}",
        f"- Multi-act items: {diagnosis.multi_act_items}",
        f"- Required gold-act appearances: {diagnosis.gold_act_requirements}",
        f"- Gold acts missing from top 12: {diagnosis.missing_top12}",
        f"- Gold acts missing from top 30: {diagnosis.missing_top30}",
        f"- First found at ranks 13 to 30: {diagnosis.first_rank_13_30}",
        f"- First found at rank 31 or later: {diagnosis.first_rank_31_plus}",
        f"- Absent from ranked pool: {diagnosis.absent_ranked_pool}",
        "",
        "## Acts occupying top-12 slots",
        "",
    ]
    lines += [f"- `lex-{lex_id}`: {count}" for lex_id, count in diagnosis.slot_taking_acts[:12]]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("ranks")
    parser.add_argument("output")
    args = parser.parse_args()
    diagnosis = diagnose(load(args.ranks, RankRow))
    from pathlib import Path

    output = Path(args.output)
    output.write_text(report(diagnosis), encoding="utf-8")
    output.with_suffix(".json").write_text(diagnosis.model_dump_json(indent=2), encoding="utf-8")
    print(report(diagnosis), end="")


def selftest() -> None:
    rows = [RankRow(id="x", group="g", type="C", gold=["lex-1/p-1", "lex-2/p-1"], ranked=[])]
    result = diagnose(rows)
    assert result.multi_act_items == 1 and result.missing_top12 == 2 and result.absent_ranked_pool == 2
    print("ok")


if __name__ == "__main__":
    main()
