"""Static source-file quality audit. No database, model, or API calls.

Run: python -m ingest.corpus_audit md_files reports/corpus-quality.csv
"""
import csv
import re
import sys
from collections import Counter
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from eval.models import FinalItem, load
from ingest.chunker import PREAMBLE, PREAMBLE_CHARS, PRIL, STATYA, STRUCTURE, chunk_file


UZBEK = re.compile(r"[ўқғҳЎҚҒҲ]")
HEADING = re.compile(r"^(#{1,6})\s+(.+)$")
PUNKT = re.compile(r"^(\d+)[.)]\s")
CHAPTER = re.compile(r"^(?:(\d+)(?:-я)?[-.\s]*(?:боб|глава)|глава\s+(\d+))\b", re.I)  # "2-боб", "8-ГЛАВА", "11-я глава", "Глава 9"
FORMULA_CUE = re.compile(r"формул", re.I)
# "/" and "*" are left out: "иностранных/многосторонних" and Markdown bold hid a lost formula
FORMULA_MARK = re.compile(r"[=≈±×÷^]|\b[KNXYZ]\s*_")
# columns a reviewer fills in; a re-run keeps them per lex_id
REVIEW = ("review_status", "decision", "id_changes")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AuditRow(Strict):
    file: str
    lex_id: str
    title_uzbek_chars: bool
    missing_status: bool
    missing_entry_date: bool
    long_headings: int
    uzbek_line_share: float
    repeated_adjacent_punkt_numbers: int
    skipped_chapter_numbers: int
    punkt_headings: int
    formula_without_marker: int
    empty_table_rows: int
    uzbek_annex_headings: int
    russian_annex_headings: int
    preamble_headings_in_path: int = 0
    inferred_chunks: int = 0
    max_path_chars: int = 0
    uzbek_annex_without_pril: bool = False
    dev_gold_citations: int = 0
    val_gold_citations: int = 0
    database_status: str | None = None
    status_mismatch: bool = False

    @property
    def flags(self) -> int:
        return sum((
            # Uzbek titles are expected: the corpus source files are named from
            # Lex's Uzbek pages while their bodies are usually Russian.
            self.missing_status, self.missing_entry_date,
            self.long_headings > 0, self.uzbek_line_share > 0.05,
            self.repeated_adjacent_punkt_numbers > 0, self.skipped_chapter_numbers > 0,
            self.punkt_headings > 0, self.formula_without_marker > 0,
            self.empty_table_rows > 0,
            self.preamble_headings_in_path > 0, self.inferred_chunks > 0,
            self.uzbek_annex_without_pril,
            self.status_mismatch,
        ))


def header(lines: list[str]) -> tuple[dict[str, str], int]:
    fields, key, end = {}, None, 1
    while end < len(lines) and lines[end].startswith("- "):
        match = re.match(r"- \*\*(.+?):\*\*\s*(.*)", lines[end])
        if match:
            key, fields[key] = match.groups()
        elif key:
            fields[key] = f"{fields[key]}; {lines[end][2:]}"
        end += 1
    return fields, end


def formula_gaps(body: list[str]) -> int:
    """Lines that announce a formula with no formula sign in the next three lines."""
    return sum(
        FORMULA_CUE.search(line) is not None and not FORMULA_MARK.search(" ".join(body[n : n + 4]))
        for n, line in enumerate(body)
    )


def _reviews(output: str) -> dict[str, dict[str, str]]:
    if not Path(output).exists():
        return {}
    with open(output, encoding="utf-8-sig", newline="") as file:
        return {row["lex_id"]: {k: row.get(k) or "" for k in REVIEW} for row in csv.DictReader(file)}


def audit_file(path: Path, gold_usage: Counter[tuple[str, str]], db_statuses: dict[str, str]) -> AuditRow:
    lines = path.read_text(encoding="utf-8").splitlines()
    fields, start = header(lines)
    body = lines[start:]
    headings = [match.group(2) for line in body if (match := HEADING.match(line))]
    text_lines = [line for line in body if line.strip()]
    punkt_numbers = [int(match.group(1)) for line in body if (match := PUNKT.match(line))]
    chapters = [int(m.group(1) or m.group(2)) for line in body if (m := CHAPTER.match(line.lstrip("# ")))]
    repeated = sum(a == b for a, b in zip(punkt_numbers, punkt_numbers[1:]))
    chapter_gaps = sum(b > a + 1 for a, b in zip(chapters, chapters[1:]))
    before_body, preamble = True, 0
    for heading in headings:
        if PRIL.match(heading) or STATYA.match(heading) or STRUCTURE.match(heading):
            before_body = False
        elif before_body and len(heading) > PREAMBLE_CHARS and PREAMBLE.search(heading):
            preamble += 1
    doc, chunks = chunk_file(path)
    uzbek_annexes = sum("ИЛОВА" in heading.upper() for heading in headings)
    return AuditRow(
        file=path.name,
        lex_id=fields.get("Lex ID", ""),
        title_uzbek_chars=bool(UZBEK.search(lines[0] if lines else "")),
        missing_status=not fields.get("Status", "").strip(" ,"),
        missing_entry_date=not fields.get("Entry into force", "").strip(" ,"),
        long_headings=sum(len(h) > 150 for h in headings),
        uzbek_line_share=round(sum(bool(UZBEK.search(line)) for line in text_lines) / max(1, len(text_lines)), 4),
        repeated_adjacent_punkt_numbers=repeated,
        skipped_chapter_numbers=chapter_gaps,
        punkt_headings=sum(bool(re.match(r"^\d+[.)]\s", h)) for h in headings),
        formula_without_marker=formula_gaps(body),
        empty_table_rows=sum(bool(re.match(r"^\|\s*(\|\s*)+$", line)) for line in body),
        uzbek_annex_headings=uzbek_annexes,
        russian_annex_headings=sum("ПРИЛОЖЕНИЕ" in h.upper() for h in headings),
        preamble_headings_in_path=preamble,
        inferred_chunks=sum(chunk["inferred"] for chunk in chunks),
        max_path_chars=max((len(chunk["path"]) for chunk in chunks), default=0),
        uzbek_annex_without_pril=bool(uzbek_annexes and any("/part-" in chunk["id"] for chunk in chunks)),
        dev_gold_citations=gold_usage[doc["lex_id"], "dev"],
        val_gold_citations=gold_usage[doc["lex_id"], "val"],
        database_status=db_statuses.get(doc["lex_id"]),
        status_mismatch=doc["lex_id"] in db_statuses and db_statuses[doc["lex_id"]] != doc["status"],
    )


def run(folder: str, output: str, db_statuses: dict[str, str] | None = None) -> list[AuditRow]:
    usage = Counter(
        (citation.split("/", 1)[0].removeprefix("lex-"), split)
        for split in ("dev", "val")
        for item in load(f"eval/golden/{split}.jsonl", FinalItem)
        for citation in item.citations
    )
    rows = sorted(
        (audit_file(path, usage, db_statuses or {}) for path in Path(folder).glob("*.md")),
        key=lambda row: (-(row.dev_gold_citations + row.val_gold_citations), -row.flags, row.file),
    )
    reviews = _reviews(output)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    fields = [*AuditRow.model_fields, "flags", *REVIEW]
    with open(output, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        blank = dict.fromkeys(REVIEW, "")
        writer.writerows(
            {**row.model_dump(), "flags": row.flags, **reviews.get(row.lex_id, blank)} for row in rows
        )
    print(f"{len(rows)} files; {sum(row.flags > 0 for row in rows)} flagged; wrote {output}")
    return rows


def _database_statuses() -> dict[str, str]:
    """Read current status metadata only; no mutation or API calls."""
    import psycopg

    from app import config

    with psycopg.connect(config.DATABASE_URL) as conn:
        return dict(conn.execute("SELECT lex_id, status FROM documents"))


def selftest() -> None:
    assert AuditRow(file="x", lex_id="1", title_uzbek_chars=False, missing_status=False, missing_entry_date=False,
                    long_headings=0, uzbek_line_share=0, repeated_adjacent_punkt_numbers=0, skipped_chapter_numbers=0,
                    punkt_headings=0, formula_without_marker=0, empty_table_rows=0, uzbek_annex_headings=0,
                    russian_annex_headings=0).flags == 0
    lost = ["2. Распределение иностранных/многосторонних разрешений по специальной формуле:", "", "Бу ерда:", ""]
    assert formula_gaps(lost) == 1
    assert formula_gaps(["по формуле:", "K = N * 0,5"]) == 0
    assert [CHAPTER.match(s).group(1) or CHAPTER.match(s).group(2) for s in ("2-боб. А", "8-ГЛАВА. Б", "11-я глава. Г", "Глава 9. В")] == ["2", "8", "11", "9"]
    print("ok")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["test"]:
        selftest()
    else:
        include_database = "--database" in args
        run(*(arg for arg in args if arg != "--database"), _database_statuses() if include_database else None)
