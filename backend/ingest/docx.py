"""A Word file of an act to corpus Markdown (the same shape lex_html makes), standard library only.

  python -m ingest.docx FILE LEX_ID OUT.md

Takes a real .docx (a zip of XML) or lex.uz's "Save in MS Word" file, which is HTML named .doc.
A Word file has no Lex ID, so the admin gives it; status and entry date come from the act card when reachable.
"""
import hashlib
import io
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from datetime import date
from pathlib import Path

from ingest import lex_fetch
from ingest.lex_html import markdown as lex_markdown

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
ANNEX = re.compile(r"^(ПРИЛОЖЕНИЕ|ИЛОВА)\b", re.I)
# place, date and number under the signature ("г. Ташкент,", "8 июня 2016 г.,", "№ 191"); lex_html drops them too
SIGNED = re.compile(r"^(г\. ?Ташкент|Тошкент ш\.|\d{1,2} \w+ \d{4} (г|й)\.|№ ?\d+)", re.I)


class DocxError(ValueError):
    """The file cannot become a corpus act; the message is shown to the admin."""


def paragraphs(data: bytes) -> list[tuple[bool, str]]:
    """(bold, text) of each non-empty paragraph of a .docx."""
    try:
        xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml")
    except (zipfile.BadZipFile, KeyError):
        raise DocxError("Это не файл .docx; сохраните документ в Word как .docx") from None
    out = []
    for p in ET.fromstring(xml).iter(W + "p"):
        text = re.sub(r"\s+", " ", "".join(t.text or "" for t in p.iter(W + "t"))).strip(" ﻿")
        runs = [r for r in p.iter(W + "r") if "".join(t.text or "" for t in r.iter(W + "t")).strip()]
        if text:  # bold only when every run is: a definition with a bold term is body text
            out.append((all(r.find(f"{W}rPr/{W}b") is not None for r in runs), text))
    return out


def _docx_markdown(data: bytes, lex_id: str, retrieved: str, status: str, entry: str) -> str:
    paras = paragraphs(data)
    title = next((text for bold, text in paras if bold), None)
    if title is None or not any(re.match(r"\d+\.", text) for _, text in paras):
        raise DocxError("В файле не найдено название (жирный абзац) или нумерованные пункты")
    lines = [f"# {title}", f"- **Lex ID:** {lex_id}", f"- **Source:** https://lex.uz/docs/{lex_id}",
             f"- **Status:** {status}", f"- **Entry into force:** {entry}", f"- **Retrieved:** {retrieved}",
             f"- **Source SHA-256:** {hashlib.sha256(data).hexdigest()}", ""]
    seen_title, annex_title_next = False, False
    for bold, text in paras:
        if not seen_title:  # the act form above the title ("ПОСТАНОВЛЕНИЕ ...") is metadata, as on lex.uz
            if bold:
                lines += [f"## {text}", ""]
                seen_title = True
        elif SIGNED.match(text):
            continue
        elif ANNEX.match(text):  # an annex starts; its bold name follows
            lines += [f"### {text}", ""]
            annex_title_next = True
        elif annex_title_next and bold:
            lines += [f"### {text}", ""]
            annex_title_next = False
        elif bold and not re.match(r"\d+\.", text):  # chapter, section or "Статья N": the chunker's structure
            lines += [f"#### {text}", ""]
        else:
            lines += [text, ""]
    return "\n".join(lines).rstrip() + "\n"


def to_markdown(data: bytes, lex_id: str) -> str:
    if not re.fullmatch(r"\d{1,10}", lex_id):
        raise DocxError("Lex ID: только цифры из ссылки lex.uz/docs/<номер>")
    try:  # status and entry date are best effort: the upload is the fallback for when lex.uz is unreachable
        status, entry = lex_fetch.card(lex_fetch.get(f"/ru/actinfo/card1/{lex_id}"))
    except lex_fetch.LexError:
        status, entry = "", ""
    retrieved = date.today().isoformat()
    if data.lstrip()[:1] == b"<":  # lex.uz "Save in MS Word": the page HTML under a .doc name
        try:
            return lex_markdown(data.decode("utf-8", errors="replace"), lex_id, retrieved, status, entry)
        except ValueError:
            raise DocxError("В файле lex.uz не найден текст документа") from None
    return _docx_markdown(data, lex_id, retrieved, status, entry)


if __name__ == "__main__":
    md = to_markdown(Path(sys.argv[1]).read_bytes(), sys.argv[2])
    Path(sys.argv[3]).write_text(md, encoding="utf-8")
    print(f"{sys.argv[3]}: {len(md)} chars")
