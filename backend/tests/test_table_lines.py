from langchain_core.documents import Document

from app import config
from app.rag import table_lines
from app.state import Lines

HEAD = "Акт > Приложение 1"
TABLE = ["| № | Наименование | Код ТН ВЭД |", "| --- | --- | --- |"]


class _Reader:
    """Stands in for the reader: names the lines that contain `word` in each fragment it is shown."""
    def __init__(self, word, fail=False):
        self.word, self.fail, self.calls = word, fail, 0

    def with_structured_output(self, schema, **kwargs):
        return self

    def invoke(self, messages):
        self.calls += 1
        fragment = messages[1].content.split("Фрагмент:\n", 1)[1].split("\n\nВопрос:", 1)[0]
        numbers = [int(line.split(":", 1)[0]) for line in fragment.splitlines() if self.word in line]
        return {"parsed": None if self.fail else Lines(lines=numbers + [999, numbers[0] if numbers else 0])}


def _piece(rows):
    return "\n".join([HEAD, *TABLE, *rows])


def _doc(piece_id, text):
    return Document(page_content=text, metadata={"id": piece_id.split("#")[0], "piece": piece_id})


def test_pick_keeps_named_lines_once_and_ignores_impossible_numbers():
    text = _piece(["| 1. | Автоклав | 8419 20 000 0 |", "| 2. | Насос | 8413 |"])
    assert table_lines.pick(_Reader("Автоклав"), "q", text) == ["| 1. | Автоклав | 8419 20 000 0 |"]
    assert table_lines.pick(_Reader("Автоклав", fail=True), "q", text) == []


def test_a_failed_read_names_no_lines_and_does_not_raise():
    class Broken(_Reader):
        def invoke(self, messages):
            raise RuntimeError("502 empty response")

    assert table_lines.pick(Broken("x"), "q", _piece(["| 1. | x | 1 |"])) == []


def test_a_punkt_in_one_piece_is_left_alone():
    reader, doc = _Reader("Автоклав"), _doc("a/pril-1", "текст")
    assert table_lines.extend(reader, "q", doc, [("a/pril-1", "текст")]) is doc
    assert reader.calls == 0


def test_shown_piece_is_kept_and_only_new_lines_from_other_pieces_are_added():
    shown = _piece(["| 1. | Насос | 8413 |", "| 2. | Автоклав малый | 8419 |"])
    other = _piece(["| 3. | Автоклав | 8419 20 000 0 |", "| 4. | Шприц | 9018 |"])
    reader = _Reader("Автоклав")
    out = table_lines.extend(reader, "q", _doc("a/pril-1#1", shown), [("a/pril-1#1", shown), ("a/pril-1#2", other)])
    assert out.page_content == shown + "\n| 3. | Автоклав | 8419 20 000 0 |"
    assert out.metadata == {"id": "a/pril-1", "piece": "a/pril-1#1"}
    assert reader.calls == 1  # the shown piece is not read again


def test_nothing_found_returns_the_shown_piece_unchanged():
    shown, other = _piece(["| 1. | Насос | 8413 |"]), _piece(["| 2. | Шприц | 9018 |"])
    doc = _doc("a/pril-1#1", shown)
    assert table_lines.extend(_Reader("Автоклав"), "q", doc, [("a/pril-1#1", shown), ("a/pril-1#2", other)]) is doc


def test_a_piece_named_almost_whole_adds_nothing():
    shown = _piece(["| 1. | Сера | 2503 |"])
    dump = _piece([f"| {n}. | Пряжа {n} | 52 |" for n in range(2, 12)])
    out = table_lines.extend(_Reader("|"), "q", _doc("a/pril-1#1", shown), [("a/pril-1#1", shown), ("a/pril-1#2", dump)])
    assert out.page_content == shown


def test_too_many_lines_are_narrowed_again_and_kept_within_the_budget(monkeypatch):
    monkeypatch.setattr(config, "TABLE_LINES_CHARS", 300)
    monkeypatch.setattr(config, "TABLE_LINES_BLOCK", 200)
    rows = [f"| {n}. | Автоклав модель {n} | 8419 |" for n in range(20)]
    filler = [f"| {n}. | Насос {n} | 8413 |" for n in range(20, 40)]
    pieces = [("a/pril-1#1", _piece(["| x | Насос | 8413 |"])), ("a/pril-1#2", _piece(rows + filler))]
    reader = _Reader("Автоклав")
    out = table_lines.extend(reader, "q", _doc(*pieces[0]), pieces)
    added = out.page_content.splitlines()[len(pieces[0][1].splitlines()):]
    assert reader.calls > 1  # one read of the other piece, then narrowing passes
    assert added and set(added) <= set(rows)
    assert len("\n".join(table_lines.header(pieces[0][1]) + added)) <= config.TABLE_LINES_CHARS


def test_header_is_the_first_line_and_the_table_header():
    assert table_lines.header(_piece(["| 1. | a | b |"])) == [HEAD, *TABLE]
    assert table_lines.header("Акт > п. 1\nтекст") == ["Акт > п. 1"]


def test_pack_splits_lines_into_blocks_under_the_size():
    assert table_lines.pack(["aa", "bb", "cc"], 5) == [["aa", "bb"], ["cc"]]
    assert table_lines.pack(["toolong"], 3) == [["toolong"]]
