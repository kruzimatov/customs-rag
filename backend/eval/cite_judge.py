"""Judge every пункт a saved run cited (NECESSARY, REDUNDANT, PARTIAL, WRONG) and check the judge against hand labels.

  python -m eval.cite_judge run RUN.jsonl OUT.jsonl [--dry]   paid unless --dry: one chat call per answered item;
                                                              --dry builds every prompt and prints the token estimate
  python -m eval.cite_judge report RUN.jsonl OUT.jsonl        offline: agreement with hand labels, F1 after dropping
  python -m eval.cite_judge test                              offline self-check

Hand labels: a cited gold пункт is NECESSARY; eval/golden/equivalents-dev.jsonl gives the rest
(extra-valid NECESSARY, same REDUNDANT, partial PARTIAL, no WRONG).
"""
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from app import config
from eval import settings
from eval.models import Equivalent, FinalItem, RunRow, Strict, dump, load
from eval.score import CACHE, SqliteCache, TokenUsage, _citation, _scores
from eval.stats import paired

Label = Literal["NECESSARY", "REDUNDANT", "PARTIAL", "WRONG"]
LABELS: tuple[Label, ...] = ("NECESSARY", "REDUNDANT", "PARTIAL", "WRONG")
HAND = {"extra-valid": "NECESSARY", "same": "REDUNDANT", "partial": "PARTIAL", "no": "WRONG"}
GOLDEN = Path(__file__).parent / "golden"

PROMPT = """Ты проверяешь ссылки в ответе ассистента по таможенному праву Узбекистана.
Для каждого процитированного пункта выбери одну метку:
NECESSARY — пункт прямо подтверждает отдельную часть ответа на вопрос: правило, условие, исключение, срок или порядок действий.
REDUNDANT — пункт верный, но ту же часть ответа уже подтверждает другой процитированный пункт, который отвечает точнее.
PARTIAL — пункт по теме, но не подтверждает утверждение: другой режим, другой случай, общая норма без нужной детали.
WRONG — пункт не подтверждает утверждение или относится к другому вопросу.
Решай по вопросу и тексту пункта. Ответ ассистента может ошибаться: не считай пункт нужным только потому, что ответ на него ссылается.
Обрати внимание на акт: та же норма из акта о другом режиме, направлении (ввоз или вывоз) или виде товара — PARTIAL или WRONG.
Верни метку для каждого пункта из списка, с одним коротким предложением причины."""


class CiteVerdict(BaseModel):
    id: str
    label: Label
    reason: str = Field(description="одно короткое предложение")


class CiteJudgement(BaseModel):
    verdicts: list[CiteVerdict]


class JudgeRow(Strict):
    id: str
    verdicts: list[CiteVerdict]


def segments(answer: str) -> list[tuple[str, list[str]]]:
    """The answer split into (text, cited пункт ids) at each [id, id] marker."""
    return [(text.strip(), [_citation(i.strip()) for i in ids.split(",")])
            for text, ids in re.findall(r"([^\[\]]*)\[([^\[\]]+)\]", answer)]


def task(row: RunRow, texts: dict[str, tuple[str, str]], asked: str = "") -> str:
    parts = "\n".join(f"{n}. {text} [{', '.join(ids)}]" for n, (text, ids) in enumerate(segments(row.answer), 1))
    cited = "\n\n".join(f"[{c}] {texts[c][0]}\n{texts[c][1][:settings.CITE_JUDGE_CHARS]}" for c in row.cited if c in texts)
    head = f"Вопрос пользователя: {asked}\nВопрос после уточнения: {row.question}" if asked else f"Вопрос: {row.question}"
    return f"{head}\n\nОтвет по частям:\n{parts}\n\nПроцитированные пункты:\n{cited}"


def judged(row: RunRow) -> bool:
    return row.status == row.expected_status == "answered" and bool(row.cited)


def _texts(rows: list[RunRow]) -> dict[str, tuple[str, str]]:
    from app.retrieval import fetch_documents

    ids = sorted({c for r in rows for c in r.cited})
    return {d.metadata["id"]: (d.metadata["path"], d.page_content) for d in fetch_documents(ids)}


def run(run_path, out, dry=False):
    """Items already in OUT are skipped, so an interrupted run resumes."""
    from langchain_core.globals import set_llm_cache
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_openai import ChatOpenAI

    done = {r.id for r in load(out, JudgeRow)} if Path(out).exists() else set()
    rows = [r for r in load(run_path, RunRow) if judged(r) and r.id not in done]
    texts = _texts(rows)
    turns = {i.id: " / ".join(i.turns) for i in load(GOLDEN / "dev.jsonl", FinalItem)}
    prompts = [(r, task(r, texts, turns.get(r.id, ""))) for r in rows]
    if dry:
        import tiktoken

        enc = tiktoken.get_encoding("o200k_base")
        tokens = sum(len(enc.encode(PROMPT + p)) for _, p in prompts)
        cites = sum(len(r.cited) for r in rows)
        out_tokens = cites * settings.CITE_JUDGE_OUT_TOKENS
        cost = (tokens * settings.CHAT_PRICE_INPUT + out_tokens * settings.CHAT_PRICE_OUTPUT) / 1e6
        print(f"{len(rows)} calls, {cites} citations, {tokens} input tokens, about {out_tokens} output: about ${cost:.2f}")
        print(prompts[0][1][:1500] if prompts else "nothing to judge")
        return
    set_llm_cache(SqliteCache(CACHE))
    usage = TokenUsage()
    llm = ChatOpenAI(model=config.CHAT_MODEL, temperature=0, timeout=config.CHAT_TIMEOUT, callbacks=[usage])
    judge = llm.with_structured_output(CiteJudgement)
    for row, prompt in prompts:
        verdicts = judge.invoke([SystemMessage(PROMPT), HumanMessage(prompt)]).verdicts
        known = [v.model_copy(update={"id": _citation(v.id.strip("[] "))}) for v in verdicts]
        dump(out, [JudgeRow(id=row.id, verdicts=[v for v in known if v.id in row.cited])], mode="a")
    print(f"{len(prompts)} calls: {usage.input} input + {usage.output} output tokens = ${usage.cost:.4f}")


def hand_labels(rows: list[RunRow], gold: dict[str, list[str]], equivalents: list[Equivalent]) -> dict[tuple[str, str], Label]:
    """(item, cited) to the hand label; pairs nobody judged are left out."""
    extra = {(e.item, e.cited): HAND[e.label] for e in equivalents}
    out = {}
    for r in rows:
        for c in r.cited:
            label = "NECESSARY" if c in gold.get(r.id, r.gold) else extra.get((r.id, c))
            if label:
                out[(r.id, c)] = label
    return out


def filtered(row: RunRow, verdicts: dict[str, Label], keep: set[str]) -> RunRow:
    """The row citing only пункты whose judge label is in keep; unjudged пункты stay."""
    return row.model_copy(update={"cited": [c for c in row.cited if verdicts.get(c, "NECESSARY") in keep]})


def report(run_path, judge_path):
    items = {i.id: i for i in load(GOLDEN / "dev.jsonl", FinalItem)}
    rows = [r.model_copy(update={"gold": items[r.id].citations}) for r in load(run_path, RunRow) if r.id in items]
    by_item = {j.id: {v.id: v.label for v in j.verdicts} for j in load(judge_path, JudgeRow)}
    hand = hand_labels(rows, {i: it.citations for i, it in items.items()}, load(GOLDEN / "equivalents-dev.jsonl", Equivalent))
    pairs = [(h, by_item[i][c]) for (i, c), h in hand.items() if c in by_item.get(i, {})]
    print(f"{len(pairs)} citations with both labels; hand label (rows) by judge label (columns)")
    count = Counter(pairs)
    print(f"{'':<11}" + "".join(f"{j:>11}" for j in LABELS))
    for h in LABELS:
        print(f"{h:<11}" + "".join(f"{count[(h, j)]:>11}" for j in LABELS))
    keep_ok = sum((h == "NECESSARY") == (j == "NECESSARY") for h, j in pairs)
    print(f"keep/drop agreement {keep_ok}/{len(pairs)} ({keep_ok / max(len(pairs), 1):.0%})")
    groups = [items[r.id].group for r in rows]
    base = [_scores(r)[3] for r in rows]
    for name, keep in (("drop WRONG", {"NECESSARY", "REDUNDANT", "PARTIAL"}), ("drop WRONG+PARTIAL", {"NECESSARY", "REDUNDANT"}),
                       ("keep NECESSARY only", {"NECESSARY"})):
        new = [_scores(filtered(r, by_item.get(r.id, {}), keep))[3] for r in rows]
        print(f"{name:<20} F1 {sum(base) / len(base):.3f} to {sum(new) / len(new):.3f}  {paired(new, base, groups)}")


def selftest():
    answer = "Срок 15 дней. [lex-1/main/st-2#3] Иначе нет. Ещё. [lex-1/main/st-3, lex-2/pril-1/p-4]"
    assert segments(answer) == [("Срок 15 дней.", ["lex-1/main/st-2"]), ("Иначе нет. Ещё.", ["lex-1/main/st-3", "lex-2/pril-1/p-4"])]
    row = RunRow(id="x", type="B", expected_status="answered", gold=["a"], status="answered", cited=["a", "b", "c"],
                 retrieved=[], answer="t [a, b] u [c]", seconds=1, question="q?")
    eq = [Equivalent(item="x", cited="b", label="no", why=""), Equivalent(item="x", cited="c", label="extra-valid", why="")]
    assert hand_labels([row], {"x": ["a"]}, eq) == {("x", "a"): "NECESSARY", ("x", "b"): "WRONG", ("x", "c"): "NECESSARY"}
    assert filtered(row, {"b": "WRONG", "c": "PARTIAL"}, {"NECESSARY", "PARTIAL"}).cited == ["a", "c"]
    prompt = task(row, {"a": ("act > п. 1", "текст a"), "b": ("act > п. 2", "текст b")})
    assert "1. t [a, b]" in prompt and "[a] act > п. 1\nтекст a" in prompt and "[c]" not in prompt.split("пункты:")[1]
    assert judged(row) and not judged(row.model_copy(update={"status": "not_found"}))
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    dry = "--dry" in args
    args = [a for a in args if a != "--dry"]
    commands = {"run": lambda *a: run(*a, dry=dry), "report": report, "test": selftest}
    commands[cmd](*args) if cmd in commands else print(__doc__)
