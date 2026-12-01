"""Lines from the other pieces of a long пункт: search shows a пункт split into pieces (big tables) by one piece,
so a row the question needs can sit in a piece the model never reads. A cheap reader reads each other piece alone
and names the lines that state what the question asks; while the named lines are too long they are read again.
Additive: the shown piece stays as it is and the lines are added under it, under the same citation.

Measured as a switch (TABLE_LINES, off), docs/RAG_RESEARCH.md R151, before it may run in the app.
"""
import logging
from concurrent.futures import ThreadPoolExecutor

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage

from app import config, prompts
from app.state import Lines

log = logging.getLogger(__name__)


def pick(llm, question: str, text: str) -> list[str]:
    """The lines of `text` the reader names for the question; [] when it names none or its reply does not parse."""
    lines = text.splitlines()
    numbered = "\n".join(f"{n}: {line}" for n, line in enumerate(lines, 1))
    try:
        reply = llm.with_structured_output(Lines, method="function_calling", include_raw=True).invoke(
            [SystemMessage(prompts.TABLE_LINES), HumanMessage(f"Фрагмент:\n{numbered}\n\nВопрос: {question}")])
    except Exception as error:  # a failed read must not fail the question: the shown piece is still there
        log.warning("table_lines reader failed: %s", type(error).__name__)
        return []
    named = reply["parsed"].lines if reply["parsed"] else []  # flash-lite sometimes answers a bare [] instead of the object
    return [lines[n - 1] for n in dict.fromkeys(named) if 1 <= n <= len(lines)]


def header(text: str) -> list[str]:
    """What every piece repeats: its first line and, inside a table, the table header (ingest.chunker._split_long)."""
    lines = text.splitlines()
    rule = next((n for n, line in enumerate(lines) if line.startswith("| ---")), None)
    return lines[:1] + (lines[rule - 1 : rule + 1] if rule and rule > 1 else [])


def pack(lines: list[str], size: int) -> list[list[str]]:
    """Lines in order, grouped into blocks of at most `size` characters (a longer line is a block alone)."""
    blocks, current = [], []
    for line in lines:
        if current and len("\n".join(current + [line])) > size:
            blocks.append(current)
            current = []
        current.append(line)
    return blocks + ([current] if current else [])


def _read(llm, question: str, texts: list[str], max_share: float = 1.0) -> list[str]:
    """Named lines of every text; a text with more than `max_share` of its lines named gives none."""
    with ThreadPoolExecutor(config.TABLE_LINES_WORKERS) as pool:
        named = list(pool.map(lambda t: pick(llm, question, t), texts))
    return [line for t, lines in zip(texts, named) for line in lines if len(lines) <= max_share * len(t.splitlines())]


def extend(llm, question: str, doc: Document, pieces: list[tuple[str, str]]) -> Document:
    """`doc` (one shown piece) with the named lines of the пункт's other pieces added under it, at most
    TABLE_LINES_CHARS with the header; `doc` itself when the пункт has one piece or nothing new is named."""
    if len(pieces) < 2:
        return doc
    head = header(pieces[0][1])
    seen = set(doc.page_content.splitlines()) | set(head)
    # a raw piece named almost whole means the reader found nothing specific in it; narrowing reads only named lines
    found = [line for line in dict.fromkeys(_read(llm, question, [t for i, t in pieces if i != doc.metadata["piece"]], config.TABLE_LINES_MAX_SHARE)) if line not in seen]
    while found and len("\n".join(head + found)) > config.TABLE_LINES_CHARS:
        narrowed = [line for line in _read(llm, question, ["\n".join(head + b) for b in pack(found, config.TABLE_LINES_BLOCK)]) if line not in seen]
        if len(narrowed) >= len(found):
            break
        found = narrowed
    kept, size = [], len("\n".join(head))
    for line in found:
        if size + len(line) + 1 > config.TABLE_LINES_CHARS:
            break
        kept.append(line)
        size += len(line) + 1
    return doc.model_copy(update={"page_content": "\n".join([doc.page_content, *kept])}) if kept else doc
