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


def _chunks(tmp_path, body):
    f = tmp_path / "doc.md"
    f.write_text(f"# Қарор\n- **Lex ID:** 123\n{body}", encoding="utf-8")
    return {c["id"]: c for c in chunk_file(f)[1]}


def test_numbered_punkt_written_as_heading_stays_a_punkt(tmp_path):
    chunks = _chunks(tmp_path, "## 1. Утвердить Перечень товаров.\nОпределить порядок маркировки.\n2. Установить сроки.\n")
    assert chunks["lex-123/main/p-1"]["text"] == "1. Утвердить Перечень товаров.\nОпределить порядок маркировки."
    assert chunks["lex-123/main/p-2"]["text"] == "2. Установить сроки."


def test_numbered_section_heading_stays_a_heading(tmp_path):
    chunks = _chunks(tmp_path, "## 1. Общие положения\n1. Настоящее положение определяет порядок.\n2. Термины.\n")
    assert chunks["lex-123/main/p-1"]["text"] == "1. Настоящее положение определяет порядок."
    assert "1. Общие положения" in chunks["lex-123/main/p-1"]["path"]


def test_no_piece_exceeds_the_limit_and_no_words_are_lost(tmp_path):
    from ingest import chunker
    header = "| Код ТН ВЭД | " + "Наименование товара по номенклатуре " * 40 + "|"
    rows = [f"| {n} | " + "Товар описание. " * 340 + "|" for n in range(4)]
    chunks = _chunks(tmp_path, "## ПРИЛОЖЕНИЕ № 1\nПЕРЕЧЕНЬ товаров\n" + "\n".join([header, "| --- | --- |", *rows]) + "\n")
    pieces = [c["text"] for i, c in sorted(chunks.items()) if i.startswith("lex-123/pril-1#")]
    assert len(pieces) > 1 and all(len(p) <= chunker.MAX_CHARS for p in pieces)
    repeated = {"ПЕРЕЧЕНЬ товаров", header, "| --- | --- |"}
    body = [line for p in pieces for line in p.splitlines() if line not in repeated]
    assert " ".join(body).split() == " ".join(rows).split()  # every word kept, in order
