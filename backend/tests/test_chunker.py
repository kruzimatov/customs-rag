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
