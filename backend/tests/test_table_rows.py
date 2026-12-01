from ingest.table_rows import file_rows

DOC = """# Қарор
- **Lex ID:** 123
- **Status:** Действующий
## ПРИЛОЖЕНИЕ № 1
ПЕРЕЧЕНЬ оборудования для фармацевтических производителей
| № | Наименование | Код ТН ВЭД |
| --- | --- | --- |
| 1. | Автоклав | 8419 20 000 0 |
| 2. | Пакеты для автоклавирования | 3923 29 900 0 |
Примечание: окончательные коды определяются при таможенном оформлении.
ПЕРЕЧЕНЬ сырья
| № | Сырьё | Код |
| --- | --- | --- |
| 1. | Глюкоза | 1702 30 |
"""


def _rows(tmp_path):
    f = tmp_path / "doc.md"
    f.write_text(DOC, encoding="utf-8")
    return {r["row_id"]: r for r in file_rows(f)}


def test_every_row_keeps_its_own_table_title_header_and_notes(tmp_path):
    rows = _rows(tmp_path)
    autoclave = rows["lex-123/pril-1/t1/r1"]
    assert autoclave["citation"] == "lex-123/pril-1"
    assert autoclave["row"] == "| 1. | Автоклав | 8419 20 000 0 |"
    assert autoclave["cells"] == ["1.", "Автоклав", "8419 20 000 0"]
    assert autoclave["header"] == ["№", "Наименование", "Код ТН ВЭД"]
    assert autoclave["title"] == ["ПЕРЕЧЕНЬ оборудования для фармацевтических производителей"]
    assert autoclave["notes"] == ["Примечание: окончательные коды определяются при таможенном оформлении.", "ПЕРЕЧЕНЬ сырья"]
    glucose = rows["lex-123/pril-1/t2/r1"]
    assert glucose["header"] == ["№", "Сырьё", "Код"]
    assert glucose["title"] == ["Примечание: окончательные коды определяются при таможенном оформлении.", "ПЕРЕЧЕНЬ сырья"]


def test_near_names_are_separate_rows_with_their_exact_text(tmp_path):
    rows = _rows(tmp_path)
    assert rows["lex-123/pril-1/t1/r2"]["row"] == "| 2. | Пакеты для автоклавирования | 3923 29 900 0 |"
    assert len(rows) == 3


def test_rows_carry_the_act_status_and_path(tmp_path):
    autoclave = _rows(tmp_path)["lex-123/pril-1/t1/r1"]
    assert autoclave["status"] == "in_force"
    assert "ПРИЛОЖЕНИЕ № 1" in autoclave["path"]


def test_row_ids_are_stable_across_runs(tmp_path):
    assert list(_rows(tmp_path)) == list(_rows(tmp_path))


def test_a_table_glued_to_the_previous_one_starts_where_numbering_restarts(tmp_path):
    f = tmp_path / "doc.md"
    f.write_text("""# Қарор
- **Lex ID:** 123
## ПРИЛОЖЕНИЕ № 1
| № | Чистые комнаты | Код |
| --- | --- | --- |
| 1. | Чашки для сэндвич-панелей | 7610 90 900 0 |
| 2. | Сэндвич-панели | 7308 90 510 0 |
| № | Оборудование | Код ТН ВЭД |
| 1. | Электротермическая коробка | 8419 89 989 0 |
| 2. | Автоклав | 8419 20 000 0 |
""", encoding="utf-8")
    rows = {r["row_id"]: r for r in file_rows(f)}
    autoclave = rows["lex-123/pril-1/t2/r2"]
    assert autoclave["row"] == "| 2. | Автоклав | 8419 20 000 0 |"
    assert autoclave["header"] == ["№", "Оборудование", "Код ТН ВЭД"]
    assert rows["lex-123/pril-1/t1/r2"]["header"] == ["№", "Чистые комнаты", "Код"]
    assert len(rows) == 4  # the inner header is a header, not a row


def test_a_section_row_stays_in_its_table_and_scopes_the_rows_after_it(tmp_path):
    f = tmp_path / "doc.md"
    f.write_text("""# Қарор
- **Lex ID:** 123
## ПРИЛОЖЕНИЕ № 1
| № | Вещество | Код |
| --- | --- | --- |
| I. Взрывчатые вещества |  |  |
| 1. | Тротил | 2904 |
| 2. | Гексоген | 2933 |
| II. Опасные продукты |  |  |
| 1. | Хлор | 2801 |
| Вещество | Класс | Код |
| --- | --- | --- |
| Бром | 2 | 2801 30 |
""", encoding="utf-8")
    rows = {r["row_id"]: r for r in file_rows(f)}
    chlorine = next(r for r in rows.values() if "Хлор" in r["row"])
    assert chlorine["row_id"].split("/")[-2] == "t1" and chlorine["header"] == ["№", "Вещество", "Код"]
    assert chlorine["section"] == "II. Опасные продукты"
    assert rows["lex-123/pril-1/t1/r2"]["section"] == "I. Взрывчатые вещества"
    bromine = next(r for r in rows.values() if "Бром" in r["row"])
    assert bromine["row_id"].endswith("/t2/r1") and bromine["header"] == ["Вещество", "Класс", "Код"]


def test_a_sub_line_scopes_only_its_own_item(tmp_path):
    f = tmp_path / "doc.md"
    f.write_text("""# Қарор
- **Lex ID:** 123
## ПРИЛОЖЕНИЕ № 1
| № | Сбор | Ставка |
| --- | --- | --- |
| 2. | За внесение изменений в ТД | 10 процентов БРВ |
| 3. | За оформление вне установленных мест | |
| а) во внерабочее время (за каждую ТД) | 25 процентов БРВ |  |
| б) за выполнение должностным лицом досмотра (за каждый час) |  |  |
| в рабочее время | 25 процентов БРВ |  |
| в выходные дни | 2-кратный размер БРВ |  |
| 4. | За хранение товаров | 3 процента БРВ |
""", encoding="utf-8")
    rows = {r["row"]: r for r in file_rows(f)}
    weekend = rows["| в выходные дни | 2-кратный размер БРВ |  |"]
    assert weekend["item"] == "| 3. | За оформление вне установленных мест | |"
    assert weekend["section"] == "б) за выполнение должностным лицом досмотра (за каждый час)"
    storage = rows["| 4. | За хранение товаров | 3 процента БРВ |"]
    assert storage["section"] == "" and storage["item"] == ""
