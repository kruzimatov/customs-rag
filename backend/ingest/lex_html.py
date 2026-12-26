"""Turn a saved official Lex HTML page into a corpus Markdown source.

Run: python -m ingest.lex_html HTML OUT.md --lex 123 --date YYYY-MM-DD
"""
import argparse
import hashlib
import re
import sys
from html.parser import HTMLParser
from pathlib import Path


BODY_CLASSES = {"ACT_TEXT", "FOOTNOTE"}
TEXT_CLASSES = BODY_CLASSES | {"ACT_TITLE", "ACT_TITLE_APPL", "APPL_BANNER_LANDSCAPE_TITLE", "ACT_FORM", "ACCEPTING_BODY"}


class LexBody(HTMLParser):
    """Extract visible Lex document elements, excluding the element toolbar."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.current: tuple[str, int, list[str]] | None = None
        self.skip_depth: int | None = None
        self.rows: list[tuple[str, str]] = []

    def handle_starttag(self, tag, attrs):
        self.depth += 1
        classes = set(dict(attrs).get("class", "").split())
        if self.current is None and classes & TEXT_CLASSES:  # the web page also marks them lx_elem; the Word export does not
            self.current = (next(c for c in classes if c in TEXT_CLASSES), self.depth, [])
        elif self.current and "lx_elem2" in classes:
            self.skip_depth = self.depth

    def handle_data(self, data):
        if self.current and self.skip_depth is None and data.strip():
            self.current[2].append(data)

    def handle_endtag(self, tag):
        if self.skip_depth == self.depth:
            self.skip_depth = None
        if self.current and self.current[1] == self.depth:
            kind, _, pieces = self.current
            text = re.sub(r"\s+", " ", "".join(pieces)).strip()
            if text:
                self.rows.append((kind, text))
            self.current = None
        self.depth -= 1


def extract(html: str) -> list[tuple[str, str]]:
    parser = LexBody()
    parser.feed(html)
    parser.close()
    return parser.rows


def markdown(raw: str, lex_id: str, retrieved: str, status: str = "", entry: str = "") -> str:
    """Corpus Markdown from one Lex page; metadata comes from the page itself (status and entry from the act card)."""
    title = re.search(r"<title>\s*&nbsp;(.+?)</title>", raw, re.S)
    name = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", title.group(1))).strip() if title else f"Lex {lex_id}"
    number_date = re.search(r"(\d+)-сон\s+(\d\d\.\d\d\.\d{4})", name)
    rows = extract(raw)
    if not any(kind == "ACT_TEXT" for kind, _ in rows):
        raise ValueError(f"no document text found on the Lex page of {lex_id}")
    first = {kind: text for kind, text in reversed(rows)}
    adopted_by = ", ".join(filter(None, [first.get("ACCEPTING_BODY"), number_date and number_date[2],
                                         number_date and f"№ {number_date[1]}"]))
    lines = [f"# {first.get('ACT_TITLE', name)}", f"- **Lex ID:** {lex_id}", f"- **Source:** https://lex.uz/docs/{lex_id}",
             f"- **Status:** {status}", f"- **Document form:** {first.get('ACT_FORM', '')}",
             f"- **Entry into force:** {entry or (number_date[2] if number_date else '')}",
             f"- **Adopted by:** {adopted_by}", f"- **Retrieved:** {retrieved}",
             f"- **Source SHA-256:** {hashlib.sha256(raw.encode()).hexdigest()}", ""]
    for kind, text in rows:
        if kind == "ACT_TITLE":
            lines += [f"## {text}", ""]
        elif kind in {"APPL_BANNER_LANDSCAPE_TITLE", "ACT_TITLE_APPL"}:
            lines += [f"### {text}", ""]
        elif kind in BODY_CLASSES:
            lines += [text, ""]
    return "\n".join(lines).rstrip() + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("html", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--lex", required=True)
    parser.add_argument("--date", required=True)
    args = parser.parse_args()
    text = markdown(args.html.read_text(encoding="utf-8"), args.lex, args.date)
    args.out.write_text(text, encoding="utf-8")
    print(f"{args.out}: {len(extract(args.html.read_text(encoding='utf-8')))} elements, {len(text)} chars")


def selftest():
    sample = ('<div class="ACT_TEXT lx_elem"><div class="lx_elem2">toolbar</div>'
              '<div>1. Visible <b>text</b>.</div></div>')
    assert extract(sample) == [("ACT_TEXT", "1. Visible text.")]
    print("lex_html selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["test"] else main()
