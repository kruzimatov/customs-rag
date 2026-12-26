import io
import zipfile

import pytest

from ingest import docx, lex_fetch
from ingest.chunker import chunk_text

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def _p(text, bold=False):
    props = "<w:rPr><w:b/></w:rPr>" if bold else ""
    return f"<w:p><w:r>{props}<w:t>{text}</w:t></w:r></w:p>"


def _bold_term(term, rest):  # "<b>term</b> rest": a definition, not a heading
    return f"<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>{term}</w:t></w:r><w:r><w:t xml:space='preserve'>{rest}</w:t></w:r></w:p>"


def _docx(*paragraphs):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", f"<w:document {NS}><w:body>{''.join(paragraphs)}</w:body></w:document>")
    return buf.getvalue()


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def unreachable(path):
        raise lex_fetch.LexError("offline")
    monkeypatch.setattr(lex_fetch, "get", unreachable)


def test_word_file_becomes_the_corpus_shape():
    data = _docx(_p("ПОСТАНОВЛЕНИЕ"), _p("Об утверждении положения", bold=True), _p("1. Утвердить положение."),
                 _p("Премьер-министр А. Б.", bold=True), _p("г. Ташкент,"), _p("№ 191"),
                 _p("ПРИЛОЖЕНИЕ к постановлению"), _p("ПОЛОЖЕНИЕ", bold=True), _p("Глава 1. Общие", bold=True),
                 _p("1. Настоящее положение."), _bold_term("товар", " — любое имущество."))
    doc, chunks = chunk_text(docx.to_markdown(data, "123"), "x.md")
    by_id = {c["id"]: c for c in chunks}
    assert doc["lex_id"] == "123" and doc["title"] == "Об утверждении положения"
    assert by_id["lex-123/main/p-1"]["text"] == "1. Утвердить положение."  # no signature, place or number
    annex = by_id["lex-123/pril-1/p-1"]
    assert "Глава 1. Общие" in annex["path"] and annex["text"].endswith("товар — любое имущество.")
    assert "ПОСТАНОВЛЕНИЕ" not in "".join(c["text"] for c in chunks)


def test_lex_word_export_is_html():
    html = '<div class="ACT_TITLE">Об утверждении</div><div class="ACT_TEXT">1. Утвердить.</div>'.encode()
    _, chunks = chunk_text(docx.to_markdown(html, "7"), "x.md")
    assert [c["text"] for c in chunks] == ["1. Утвердить."]


@pytest.mark.parametrize("data, lex_id, message", [
    (b"PK not a zip", "1", ".docx"),
    (_docx(_p("text without a title")), "1", "название"),
    (_docx(_p("Title", bold=True), _p("1. x")), "abc", "Lex ID"),
])
def test_bad_files_get_a_clear_reason(data, lex_id, message):
    with pytest.raises(docx.DocxError, match=message):
        docx.to_markdown(data, lex_id)
