"""Dev-only diagnosis of gold provisions missed inside an act already in a saved 30-pool.

Uses saved rankings, cached Gemini vectors, and read-only local SQL. It never calls
an embedding service and never writes to the database.
"""
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict

from app import config
from app.db import pool
from eval.models import RunRow, load

VECTOR_CACHE = Path("eval/.query-vectors.json")
RUN = Path("eval/score-dev-fixed12-flash-tuned.jsonl")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Miss(Strict):
    item: str
    group: str
    gold: str
    act_best_pool_rank: int
    in_act_gold_rank: int | None
    neighbour_of_shown: bool
    same_section_far: bool
    different_annex: bool
    gold_chars: int
    shown_act_median_chars: float | None
    primary_cause: str


def citation(value: str) -> str:
    return value.split("#", 1)[0]


def act(value: str) -> str:
    return value.split("/", 1)[0]


def section(value: str) -> str:
    return re.sub(r"/(?:p|st)-\d+$", "", value)


def number(value: str) -> int | None:
    match = re.search(r"/(?:p|st)-(\d+)$", value)
    return int(match.group(1)) if match else None


def annex(value: str) -> str | None:
    match = re.search(r"/pril-(\d+)(?:/|$)", value)
    return match.group(1) if match else None


def median(values: list[int]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    return float(ordered[middle]) if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def lengths(ids: set[str]) -> dict[str, int]:
    query = """
        SELECT split_part(id, '#', 1), sum(char_length(text))
        FROM chunks
        WHERE split_part(id, '#', 1) = ANY(%s)
        GROUP BY split_part(id, '#', 1)
    """
    with pool.connection() as conn:
        return dict(conn.execute(query, (list(ids),)).fetchall())


def in_act_rank(vector: np.ndarray, lex_id: str, gold: str) -> int | None:
    column = config.EMBED_COLUMN
    query = f"""
        SELECT split_part(id, '#', 1)
        FROM chunks
        WHERE lex_id = %s AND {column} IS NOT NULL
        GROUP BY split_part(id, '#', 1)
        ORDER BY min({column} <=> %s)
    """
    with pool.connection() as conn:
        ids = [row[0] for row in conn.execute(query, (lex_id, vector))]
    return ids.index(gold) + 1 if gold in ids else None


def cause(gold: str, shown: list[str], gold_chars: int, shown_median: float | None) -> tuple[bool, bool, bool, str]:
    g_section, g_number = section(gold), number(gold)
    same_section = [item for item in shown if section(item) == g_section]
    is_neighbour = bool(g_number is not None and any(
        (shown_number := number(item)) is not None and abs(g_number - shown_number) <= 3 for item in same_section
    ))
    far = bool(same_section) and not is_neighbour
    other_annex = bool(annex(gold) and any(annex(item) and annex(item) != annex(gold) for item in shown))
    if is_neighbour:
        primary = "neighbour_of_shown"
    elif far:
        primary = "same_section_far"
    elif other_annex:
        primary = "different_annex"
    elif shown_median and gold_chars <= shown_median / 2:
        primary = "very_short"
    elif shown_median and gold_chars >= shown_median * 2:
        primary = "very_long"
    else:
        primary = "other_in_act"
    return is_neighbour, far, other_annex, primary


def diagnose(rows: list[RunRow], vectors: dict[str, list[float]]) -> list[Miss]:
    targets = [
        (row, gold)
        for row in rows if row.gold
        for gold in row.gold
        if gold not in row.candidates and act(gold) in {act(item) for item in row.candidates}
    ]
    ids = {gold for _, gold in targets} | {item for row, _ in targets for item in row.retrieved}
    char_lengths = lengths(ids)
    key = f"{config.EMBED_MODEL}:{config.EMBED_DIMENSIONS}"
    misses = []
    for row, gold in targets:
        pool_act = [item for item in row.candidates if act(item) == act(gold)]
        shown_act = [item for item in row.retrieved if act(item) == act(gold)]
        shown_median = median([char_lengths[item] for item in shown_act if item in char_lengths])
        nearby, far, other_annex, primary = cause(gold, shown_act, char_lengths[gold], shown_median)
        vector = np.array(vectors[f"{key}|{row.question}"])
        misses.append(Miss(
            item=row.id,
            group=row.id,
            gold=gold,
            act_best_pool_rank=row.candidates.index(pool_act[0]) + 1,
            in_act_gold_rank=in_act_rank(vector, act(gold).removeprefix("lex-"), gold),
            neighbour_of_shown=nearby,
            same_section_far=far,
            different_annex=other_annex,
            gold_chars=char_lengths[gold],
            shown_act_median_chars=shown_median,
            primary_cause=primary,
        ))
    return misses


def report(misses: list[Miss]) -> str:
    counts = Counter(miss.primary_cause for miss in misses)
    lines = ["# In-act pool-miss diagnosis", "", f"- Within-act pool misses: {len(misses)}", "", "## Primary cause", ""]
    lines += [f"- `{name}`: {count}" for name, count in counts.most_common()]
    lines += ["", "## Per-miss data", "", "| Item | Gold | Act rank in pool | In-act rank | Cause | Gold chars | Shown-act median chars |", "| --- | --- | ---: | ---: | --- | ---: | ---: |"]
    lines += [
        f"| `{miss.item}` | `{miss.gold}` | {miss.act_best_pool_rank} | {miss.in_act_gold_rank or 'absent'} | {miss.primary_cause} | {miss.gold_chars} | {miss.shown_act_median_chars or 0:.0f} |"
        for miss in misses
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    rows = load(RUN, RunRow)
    vectors = json.loads(VECTOR_CACHE.read_text())
    misses = diagnose(rows, vectors)
    output = Path("reports/in-act-pool-diagnosis-r141.md")
    output.write_text(report(misses), encoding="utf-8")
    output.with_suffix(".json").write_text(json.dumps([m.model_dump() for m in misses], ensure_ascii=False, indent=2), encoding="utf-8")
    print(report(misses), end="")


if __name__ == "__main__":
    main()
