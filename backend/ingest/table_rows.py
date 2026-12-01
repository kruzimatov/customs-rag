"""Source-exact table rows: every row of a Markdown table inside a пункт, kept with its own table's context.

A пункт (often an annex) can hold several tables. Each row keeps the exact source line, its cells, its table's
header, the text right before the table (title, scope) and right after it (notes), the act's status, the path and
the пункт's citation. A text block between two tables is both the notes of the first and the title of the second.
This is not legal verification: code keeps the source and its context; applicability is judged by Decide and the user.

Run: python -m ingest.table_rows md_files      (counts only)
"""
import re
import sys
from pathlib import Path

from ingest.chunker import file_units

RULE = re.compile(r"^\|\s*:?-{3,}")  # the Markdown line under a table header: | --- | --- |
NUMBER = re.compile(r"^(\d+)[.)]?$")  # a row number in the first cell: 1. or 1) or 1


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _blocks(lines: list[str]) -> list[tuple[str, list[str]]]:
    """Consecutive table lines and consecutive text lines, in order."""
    out: list[tuple[str, list[str]]] = []
    for line in lines:
        kind = "table" if line.lstrip().startswith("|") else "text"
        if out and out[-1][0] == kind:
            out[-1][1].append(line)
        else:
            out.append((kind, [line]))
    return out


def _filled(line: str) -> int:
    return sum(1 for c in cells(line) if c)


def _number(line: str) -> int | None:
    m = NUMBER.match(cells(line)[0])
    return int(m.group(1)) if m else None


def _segments(block: list[str]) -> list[tuple[list[str], list[str]]]:
    """(header cells, rows) for each table glued into one block of table lines. A new table starts at a | --- |
    rule (the line above it is its header) or where row numbers restart at 1 after an un-numbered row with two or
    more filled cells (that row is its header). An un-numbered row with one filled cell is a section of the table."""
    rules = [k for k, line in enumerate(block) if RULE.match(line.strip())]
    starts = [(k - 1, k + 1) for k in rules if k > 0] or [(None, 0)]
    out = []
    for n, (head, first) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(block)
        header, rows, last = cells(block[head]) if head is not None else [], [], 0
        for line in block[first:end]:
            num = _number(line)
            if num == 1 and last > 1 and rows and _number(rows[-1]) is None and _filled(rows[-1]) >= 2:
                out.append((header, rows[:-1]))
                header, rows = cells(rows[-1]), []
            rows.append(line)
            last = num if num is not None else last
        out.append((header, rows))
    return out


def _scoped(rows: list[str]) -> list[tuple[str, str, str]]:
    """(row, section, item) for each row. A one-cell row followed by a row numbered 1 is a section of the table and
    lasts until the next such row; any other one-cell row is a sub-section of the current item and ends at the next
    numbered row. item: the numbered row an un-numbered row belongs to."""
    top = sub = item = ""
    out = []
    for k, line in enumerate(rows):
        num = _number(line)
        if num is None and _filled(line) == 1:
            text = next(c for c in cells(line) if c)
            if k + 1 < len(rows) and _number(rows[k + 1]) == 1:
                top, sub, item = text, "", ""
            else:
                sub = text
        elif num is not None:
            sub, item = "", ""
        out.append((line, sub or top, item))
        if num is not None:
            item = line
    return out


def tables(lines: list[str]) -> list[dict]:
    """Each table of a пункт: its title lines, header cells, rows with their section and item, and note lines."""
    blocks, out = _blocks(lines), []
    text_at = lambda m: blocks[m][1] if 0 <= m < len(blocks) and blocks[m][0] == "text" else []
    for n, (kind, block) in enumerate(blocks):
        if kind != "table":
            continue
        for header, rows in _segments(block):
            out.append({"title": text_at(n - 1), "header": header, "rows": _scoped(rows), "notes": text_at(n + 1)})
    return out


def file_rows(path) -> list[dict]:
    doc, units = file_units(path)
    out = []
    for unit in units:
        for t, table in enumerate(tables(unit["lines"]), 1):
            for r, (row, section, item) in enumerate(table["rows"], 1):
                out.append({"row_id": f"{unit['id']}/t{t}/r{r}", "citation": unit["id"], "lex_id": doc["lex_id"],
                            "status": doc["status"], "entry_into_force": doc["entry_into_force"],
                            "source_url": doc["source_url"], "path": unit["path"], "title": table["title"],
                            "header": table["header"], "section": section, "item": item, "row": row, "cells": cells(row),
                            "notes": table["notes"]})
    return out


if __name__ == "__main__":
    files = sorted(Path(sys.argv[1] if len(sys.argv) > 1 else "md_files").glob("*.md"))
    rows = [r for f in files for r in file_rows(f)]
    print(f"files {len(files)}  rows {len(rows)}  citations with rows {len({r['citation'] for r in rows})}  "
          f"tables {len({r['row_id'].rsplit('/', 1)[0] for r in rows})}  rows without header {sum(not r['header'] for r in rows)}")
