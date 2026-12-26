import pytest

from ingest import lex_fetch
from ingest.lex_fetch import LexError, card, fetch, lex_id_of

UZ = """<title>&nbsp;191-сон 08.06.2016.&nbsp;Қарор</title>
<div onclick="openUrl('/ru/docs/2')" title="На русском">Рус</div>"""
RU = """<title>&nbsp;191-сон 08.06.2016.&nbsp;Постановление</title>
<div class="ACT_FORM lx_elem">Постановление</div><div class="ACT_TITLE lx_elem">Об утверждении положения</div>
<div class="ACCEPTING_BODY lx_elem">Кабинета Министров</div>
<div class="ACT_TEXT lx_elem"><div class="lx_elem2">toolbar</div>1. Утвердить положение.</div>"""
CARD = "<tr><td>Статус акта</td><td>Действующий</td></tr><tr><td>Дата вступления в силу</td><td>13.06.2016</td></tr>"


@pytest.mark.parametrize("url", ["https://lex.uz/docs/123", "https://lex.uz/ru/docs/123?ONDATE=1#5", "http://www.lex.uz/docs/123/"])
def test_link_gives_lex_id(url):
    assert lex_id_of(url) == "123"


def test_other_links_are_refused():
    with pytest.raises(LexError):
        lex_id_of("https://evil.example/lex.uz/docs/1")


def test_card_reads_status_and_entry():
    assert card(CARD) == ("Действующий", "13.06.2016")


def test_uzbek_link_follows_to_russian_page(monkeypatch):
    pages = {"/ru/docs/1": UZ, "/ru/docs/2": RU, "/ru/actinfo/card1/2": CARD}
    monkeypatch.setattr(lex_fetch, "get", pages.__getitem__)
    lex_id, md = fetch("https://lex.uz/docs/1")
    assert lex_id == "2"
    assert "- **Lex ID:** 2" in md and "- **Status:** Действующий" in md and "toolbar" not in md
    assert "- **Adopted by:** Кабинета Министров, 08.06.2016, № 191" in md
    assert "1. Утвердить положение." in md


def test_page_without_russian_text_is_a_clear_error(monkeypatch):
    pages = {"/ru/docs/1": UZ, "/ru/docs/2": "<title>x</title>", "/ru/actinfo/card1/2": CARD}
    monkeypatch.setattr(lex_fetch, "get", pages.__getitem__)
    with pytest.raises(LexError, match="нет русского текста"):
        fetch("https://lex.uz/docs/1")
