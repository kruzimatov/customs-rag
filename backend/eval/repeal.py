"""R76 step A: repeal links parsed from the corpus, and how often retrieved or gold пункты rest on repealed text. Offline.

  python -m eval.repeal build    local SQL only: every "признать утратившим(и) силу" command that names an act of our
                                 corpus by date and number -> eval/repeal-links.jsonl (whole act, or the пункты/статьи named)
  python -m eval.repeal report   repealed share of the R72 rank cache (top 12, top 30) and of dev gold; status labels vs links
  python -m eval.repeal test     offline self-check

Acts are matched on (adoption date, number digits) from documents.adopted_by ("..., 25.02.2021, № 101").
Keep rule for going on to step B, set before the run: repealed citations in the dev top 12 on at least 5% of questions.
"""
import re
import sys
from pathlib import Path

from pydantic import BaseModel

from eval.act_quota import RANKS, RankRow
from eval.models import load

OUT = Path(__file__).parent / "repeal-links.jsonl"
MONTHS = {m: n for n, m in enumerate(["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября",
                                      "октября", "ноября", "декабря"], 1)}
REF = re.compile(r"от\s+(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(\d{4})\s*(?:года|г\.)?\s*№+\s*([^\s«,;:]+)", re.I)
REPEAL = re.compile(r"утратив\w*\s+(?:свою\s+)?силу", re.I)
PART = re.compile(r"\b(пункт|подпункт|абзац|стать|приложени|глав|раздел|част|позици|строк|утвержденн)", re.I)
QUOTED = re.compile(r"«[^»]*»")
NUMBERS = re.compile(r"\b(пункт|стать)[а-яё]*\s+((?:\d+(?:\s*(?:,|и)\s*)?)+)", re.I)
ADOPTED = re.compile(r"(\d\d)\.(\d\d)\.(\d{4}),\s*№\s*(\S+)")


class Link(BaseModel):
    source: str        # пункт that holds the repeal command
    target: str        # lex_id of the repealed act
    whole: bool        # True: the whole act; False: only `ids` (empty when the parts could not be parsed)
    ids: list[str]


def digits(number: str) -> str:
    return re.sub(r"\D", "", number.split("/")[0])


def key(day: str, month: int, year: str, number: str) -> tuple[str, str]:
    return f"{year}-{month:02d}-{int(day):02d}", digits(number)


def act_keys(rows: list[tuple[str, str | None]]) -> dict[tuple[str, str], str]:
    out = {}
    for lex, adopted in rows:
        if adopted and (m := ADOPTED.search(adopted)):
            out[key(m[1], int(m[2]), m[3], m[4])] = lex
    return out


def clause(text: str, start: int, end: int) -> tuple[str, str]:
    """Words of the reference's line before it, and the lines after it up to the next reference (for "В Указе ... №:" lists)."""
    head = text[text.rfind("\n", 0, start) + 1 : start]
    head = head[max(head.rfind(";"), head.rfind(")")) + 1 :] if not REPEAL.search(head) else head
    nxt = REF.search(text, end)
    return head, text[end : nxt.start() if nxt else len(text)]


def parse(cid: str, text: str, acts: dict[tuple[str, str], str], path: str = "") -> list[Link]:
    """Links from one chunk; `path` counts as repeal context (annex "ПЕРЕЧЕНЬ ... утративших силу")."""
    listed = bool(REPEAL.search(path))
    if not (listed or REPEAL.search(text)):
        return []
    links = []
    for m in REF.finditer(text):
        target = acts.get(key(m[1], MONTHS[m[2].lower()], m[3], m[4]))
        if not target or cid.startswith(f"lex-{target}/"):
            continue
        head, tail = clause(text, m.start(), m.end())
        line_end = text.find("\n", m.end())
        rest = text[m.end() : line_end if line_end >= 0 else len(text)]
        if rest.rstrip().endswith(":"):  # amendment list: only the lines that repeal are parts of the target
            span = " ".join(line for line in tail.splitlines() if REPEAL.search(line))
            if not span:
                continue
            whole = False
        else:
            if not (listed or REPEAL.search(head) or REPEAL.search(rest) or REPEAL.search(text.split("\n", 1)[0])):
                continue
            span, whole = head, not PART.search(QUOTED.sub("", head))
        ids = [] if whole or re.search(r"приложени", span, re.I) else [
            f"lex-{target}/main/{'st' if kind.lower().startswith('стать') else 'p'}-{n}"
            for kind, nums in NUMBERS.findall(span) for n in re.findall(r"\d+", nums)]
        links.append(Link(source=cid.split("#")[0], target=f"lex-{target}", whole=whole, ids=ids))
    return links


def build() -> None:
    from app.db import pool

    with pool.connection() as conn:
        acts = act_keys(conn.execute("SELECT lex_id, adopted_by FROM documents").fetchall())
        rows = conn.execute("SELECT id, text, path FROM chunks WHERE text ~* %s OR path ~* %s", (REPEAL.pattern,) * 2).fetchall()
    links = list({(l.source, l.target, l.whole, tuple(l.ids)): l for cid, t, p in rows for l in parse(cid, t, acts, p)}.values())
    OUT.write_text("".join(l.model_dump_json() + "\n" for l in links), encoding="utf-8")
    print(f"{len(acts)} acts keyed by date and number; {len(rows)} chunks with repeal words; {len(links)} links "
          f"({sum(l.whole for l in links)} whole act, {sum(not l.whole and bool(l.ids) for l in links)} parts parsed, "
          f"{sum(not l.whole and not l.ids for l in links)} parts unparsed) -> {OUT.name}")


def repealed(links: list[Link]) -> tuple[set[str], set[str], set[str]]:
    """Acts repealed whole, пункты repealed by ID, acts with some unparsed part repealed."""
    return ({l.target for l in links if l.whole}, {i for l in links for i in l.ids},
            {l.target for l in links if not l.whole and not l.ids})


def hit(cid: str, whole: set[str], ids: set[str]) -> bool:
    return cid.split("/")[0] in whole or cid in ids


def report() -> None:
    from app.db import pool

    links = load(OUT, Link)
    whole, ids, vague = repealed(links)
    with pool.connection() as conn:
        status = dict(conn.execute("SELECT 'lex-' || lex_id, status FROM documents").fetchall())
    print(f"{len(links)} links: {len(whole)} acts repealed whole, {len(ids)} пункты/статьи by ID, {len(vague)} acts with unparsed parts")
    print(f"whole-repealed acts by status label: "
          f"{ {s: sum(status.get(a) == s for a in whole) for s in ('in_force', 'repealed', 'unknown')} }")
    rows = load(RANKS, RankRow)
    for name, part in (("top 12", 12), ("top 30", 30)):
        lists = [[x.id for x in r.ranked[:part]] for r in rows]
        bad = [[c for c in ls if hit(c, whole, ids)] for ls in lists]
        print(f"\n{name}: {sum(map(len, bad))} of {sum(map(len, lists))} citations rest on repealed text; "
              f"{sum(bool(b) for b in bad)} of {len(rows)} questions have at least one "
              f"({sum(bool(b) for b in bad) / len(rows):.1%}); acts with unparsed repealed parts on "
              f"{sum(any(c.split('/')[0] in vague for c in ls) for ls in lists)} questions")
    gold = [(r.id, g) for r in rows for g in r.gold if hit(g, whole, ids)]
    print(f"\ndev gold citing repealed text: {len(gold)} of {sum(len(r.gold) for r in rows)}: {gold[:20]}")
    sources = {l.target: l.source for l in links if l.whole}
    print("whole-repealed acts that appear in a top 12:")
    for a in sorted({c.split('/')[0] for r in rows for c in [x.id for x in r.ranked[:12]]} & whole):
        print(f"  {a} ({status.get(a)}) repealed by {sources[a]}")


def test() -> None:
    acts = act_keys([("5313465", "Кабинет Министров — Премьер-министр, А. Арипов, 25.02.2021, № 101"),
                     ("4787", "Президент, 23.07.2020, № 4787"), ("6033", "Президент, 23.07.2020, № 6033")])
    whole = parse("lex-9/pril-23/p-22", "22. Постановление Кабинета Министров от 25 февраля 2021 года № 101 «Об аудите»", acts)
    assert whole == [] , "no repeal words in the chunk"
    whole = parse("lex-9/pril-23/p-22", "Признать утратившими силу:\n22) постановление Кабинета Министров от 25 февраля "
                  "2021 года № 101 «Об аудите»;", acts)
    assert [(l.target, l.whole) for l in whole] == [("lex-5313465", True)]
    listed = parse("lex-9/pril-5/p-22", "22. Постановление Кабинета Министров «Об утверждении Положения о порядке» от 25 февраля "
                   "2021 года № 101 .", acts, "ПРИЛОЖЕНИЕ 5 > ПЕРЕЧЕНЬ решений, утративших свою силу > п. 22")
    assert [(l.target, l.whole) for l in listed] == [("lex-5313465", True)]
    annex = parse("lex-9/part-1/p-12", "12. Считать утратившим силу Временное положение, утвержденное постановлением "
                  "Кабинета Министров от 25 февраля 2021 года № 101.", acts)
    assert [(l.whole, l.ids) for l in annex] == [(False, [])]
    part = parse("lex-9/pril-1/p-3", "3. В Указе Президента от 23 июля 2020 года № УП-6033 «О системе»:\nа) в пункте 1 :\n"
                 "абзац второй исключить;\nб) пункты 2 , 3 и 9 признать утратившими силу.", acts)
    assert [(l.target, l.whole, l.ids) for l in part] == [("lex-6033", False, ["lex-6033/main/p-2", "lex-6033/main/p-3", "lex-6033/main/p-9"])]
    stat = parse("lex-9/main/p-2", "2. Признать утратившим силу пункт 7 постановления от 23 июля 2020 года № ПП-4787", acts)
    assert [(l.whole, l.ids) for l in stat] == [(False, ["lex-4787/main/p-7"])]
    assert hit("lex-1/main/p-1", {"lex-1"}, set()) and not hit("lex-2/main/p-1", {"lex-1"}, {"lex-2/main/p-2"})
    print("ok")


if __name__ == "__main__":
    {"build": build, "report": report, "test": test}[sys.argv[1]]()
