from ingest.chunker import chunk_file

DOC = """# {title}
- **Lex ID:** 123
## ПОСТАНОВЛЕНИЕ КАБИНЕТА МИНИСТРОВ
## О мерах по таможенному контролю
1. Утвердить положение.
## ПРИЛОЖЕНИЕ № 1
ПОЛОЖЕНИЕ о порядке таможенного контроля
1. Настоящее положение определяет порядок.
"""


def _paths(tmp_path, title):
    f = tmp_path / "doc.md"
    f.write_text(DOC.format(title=title), encoding="utf-8")
    return {c["id"]: c["path"] for c in chunk_file(f)[1]}


def test_russian_title_and_annex_name_in_path(tmp_path):
    paths = _paths(tmp_path, "Вазирлар Маҳкамасининг қарори")
    assert paths["lex-123/main/p-1"].startswith(
        "Вазирлар Маҳкамасининг қарори > ПОСТАНОВЛЕНИЕ КАБИНЕТА МИНИСТРОВ О мерах по таможенному контролю > ")
    assert "ПРИЛОЖЕНИЕ № 1 > ПОЛОЖЕНИЕ о порядке таможенного контроля > п. 1" in paths["lex-123/pril-1/p-1"]


def test_russian_title_not_repeated_when_file_title_has_it(tmp_path):
    paths = _paths(tmp_path, "ПОСТАНОВЛЕНИЕ КАБИНЕТА МИНИСТРОВ О мерах по таможенному контролю")
    assert paths["lex-123/main/p-1"].count("ПОСТАНОВЛЕНИЕ") == 1


def test_preamble_heading_also_becomes_a_preamble_chunk(tmp_path):
    preamble = "В целях дальнейшего совершенствования порядка таможенного контроля и создания благоприятных условий для участников внешнеэкономической деятельности Кабинет Министров постановляет:"
    f = tmp_path / "doc.md"
    f.write_text(f"# Қарор\n- **Lex ID:** 123\n## {preamble}\n1. Утвердить положение.\n", encoding="utf-8")
    chunks = {c["id"]: c for c in chunk_file(f)[1]}
    assert chunks["lex-123/main/preamble"]["text"] == preamble
    assert "lex-123/main/p-1" in chunks
