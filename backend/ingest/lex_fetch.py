"""A lex.uz link to corpus Markdown: the Russian text, status and entry date from the act card.

  python -m ingest.lex_fetch https://lex.uz/docs/2978666 OUT.md

The corpus keeps the ID of the page whose text it holds, so an Uzbek link is followed to its Russian page.
Acts with no Russian text on lex.uz yet fail with a clear error; upload a Word file for those.
"""
import re
import sys
import urllib.request
from datetime import date
from html import unescape
from pathlib import Path

from app import config
from ingest.chunker import STATUS
from ingest.lex_html import markdown

BASE = "https://lex.uz"
RUSSIAN_LINK = re.compile(r"""openUrl\('/ru/docs/(\d+)'\)"\s+title="На русском\"""")


class LexError(ValueError):
    """The link or page cannot become a corpus act; the message is shown to the admin."""


def lex_id_of(url: str) -> str:
    m = re.fullmatch(r"https?://(?:www\.)?lex\.uz/(?:\w\w/)?docs/(\d+)/?(?:[?#].*)?", url.strip())
    if not m:
        raise LexError("Not a lex.uz document link (expected https://lex.uz/docs/<number>)")
    return m[1]


def get(path: str) -> str:
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=config.LEX_TIMEOUT) as r:
            return r.read().decode("utf-8")
    except OSError as e:  # URLError, HTTPError and timeouts are all OSError
        raise LexError(f"lex.uz did not return {path} ({e}); if the server cannot reach lex.uz, upload a Word file") from e


def card(raw: str) -> tuple[str, str]:
    """Status and entry-into-force date from the act card page (table rows label, value)."""
    cells = [unescape(c).strip() for c in re.sub(r"<[^>]+>", "\n", raw).split("\n") if c.strip()]
    after = {label: cells[i + 1] for i, label in enumerate(cells[:-1])}
    status = after.get("Статус акта", "")
    entry = after.get("Дата вступления в силу", "")
    return (status if status.lower() in STATUS else ""), (entry if re.fullmatch(r"\d\d\.\d\d\.\d{4}", entry) else "")


def fetch(url: str) -> tuple[str, str]:
    """(lex_id, Markdown) for a lex.uz link."""
    lex_id = lex_id_of(url)
    page = get(f"/ru/docs/{lex_id}")
    if m := RUSSIAN_LINK.search(page):  # an Uzbek original: the Russian translation is another page
        lex_id, page = m[1], get(f"/ru/docs/{m[1]}")
    status_entry = card(get(f"/ru/actinfo/card1/{lex_id}"))
    try:
        text = markdown(page, lex_id, date.today().isoformat(), *status_entry)
    except ValueError:
        raise LexError(f"lex.uz has no Russian text for act {lex_id} yet; upload a Word file instead") from None
    return lex_id, text


if __name__ == "__main__":
    lex, md = fetch(sys.argv[1])
    Path(sys.argv[2]).write_text(md, encoding="utf-8")
    print(f"{sys.argv[2]}: act {lex}, {len(md)} chars")
