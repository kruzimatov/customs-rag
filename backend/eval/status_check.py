"""Status decided by code (review W2): the model lists what the question asks and which shown пункт states each item;
code turns that into answered / not_found / clarification_needed. Fixed context: the 12 пункты a saved run showed.

  python -m eval.status_check run RUN.jsonl OUT.jsonl [--dry]   paid unless --dry: one structured call per question;
                                                                 resumes, cached
  python -m eval.status_check report RUN.jsonl OUT.jsonl GOLDEN.jsonl [EQUIVALENTS.jsonl]   offline, paired vs RUN
  python -m eval.status_check test                               offline self-check

Where code says answered, the saved answer and citations are reused; a question the saved run did not answer has no
saved answer, so it scores as answered with no citations (counted and printed).
"""
import sys
from pathlib import Path

from pydantic import BaseModel

from app import config
from eval import prompts, settings
from eval.models import FinalItem, RunRow, Status, dump, load
from eval.score import _scores, accepted
from eval.stats import estimate, paired


class AskedItem(BaseModel):
    item: str
    punkt_id: str | None = None  # dump drops None, so loading needs the default


class Coverage(BaseModel):
    specific: bool
    items: list[AskedItem]


class CoverageRow(Coverage):
    id: str


def decide(c: Coverage, shown: set[str]) -> Status:
    """The model's IDs count only when they were really shown."""
    if not c.specific:
        return "clarification_needed"
    if not any((i.punkt_id or "").strip("[] ") in shown for i in c.items):
        return "not_found"
    return "answered"


def apply(row: RunRow, c: Coverage) -> RunRow:
    status = decide(c, set(row.retrieved))
    cited = row.cited if status == "answered" and row.status == "answered" else []
    return row.model_copy(update={"status": status, "cited": cited})


def run(run_path: str, out: str, dry: bool):
    from app.graph import context
    from app.retrieval import fetch_documents

    done = {r.id for r in load(out, CoverageRow)} if Path(out).exists() else set()
    rows = [r for r in load(run_path, RunRow) if r.id not in done and r.question]
    tasks = {r.id: f"Пункты:\n{context(fetch_documents(r.retrieved[:config.TOP_K]))}\n\nВопрос: {r.question}" for r in rows}
    if dry:
        import tiktoken

        enc = tiktoken.get_encoding("o200k_base")
        tokens = sum(len(enc.encode(prompts.STATUS_ITEMS + t)) for t in tasks.values())
        cost = (tokens * settings.CHAT_PRICE_INPUT + len(rows) * 150 * settings.CHAT_PRICE_OUTPUT) / 1e6
        print(f"{len(rows)} questions, {tokens} input tokens: about ${cost:.2f}")
        return
    from langchain_core.globals import set_llm_cache
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_openai import ChatOpenAI

    from eval.score import CACHE, SqliteCache, TokenUsage

    set_llm_cache(SqliteCache(CACHE))
    usage = TokenUsage()
    llm = ChatOpenAI(model=config.CHAT_MODEL, temperature=0, timeout=config.CHAT_TIMEOUT, callbacks=[usage])
    check = llm.with_structured_output(Coverage)
    for r in rows:
        c = check.invoke([SystemMessage(prompts.STATUS_ITEMS), HumanMessage(tasks[r.id])])
        dump(out, [CoverageRow(id=r.id, **c.model_dump())], mode="a")
    print(usage)


def report(run_path: str, out: str, golden: str, equivalents: str | None):
    items = {i.id: i for i in load(golden, FinalItem)}
    cov = {c.id: c for c in load(out, CoverageRow)}
    base = [r.model_copy(update={"gold": items[r.id].citations}) for r in load(run_path, RunRow) if r.id in cov and r.id in items]
    new = [apply(r, cov[r.id]) for r in base]
    groups = [items[r.id].group for r in base]
    print(f"{len(base)} questions; answered by code without a saved answer: "
          f"{sum(n.status == 'answered' and b.status != 'answered' for n, b in zip(new, base))}")
    for name, rows in (("base", base), ("code", new)):
        wrong = {}
        for r in rows:
            if r.status != r.expected_status:
                wrong[(r.expected_status, r.status)] = wrong.get((r.expected_status, r.status), 0) + 1
        print(f"{name} wrong status (expected, got): {wrong}")
    stopped = sum(r.expected_status == "answered" and r.status != "answered" for r in new)
    print(f"answerable wrongly stopped: base {sum(r.expected_status == 'answered' and r.status != 'answered' for r in base)}, code {stopped}")
    valid = accepted(equivalents) if equivalents else {}
    for name, v in (("strict", None), ("valid", valid)) if equivalents else (("strict", None),):
        f = lambda rows: [float(_scores(r, v and v.get(r.id))[3]) for r in rows]
        print(f"{name} F1 base {estimate(f(base), groups)}\n{name} F1 code {estimate(f(new), groups)}\n"
              f"{name} code - base {paired(f(new), f(base), groups)}")


def selftest():
    shown = {"a/p-1", "a/p-2"}
    item = lambda pid: AskedItem(item="x", punkt_id=pid)
    assert decide(Coverage(specific=False, items=[item("a/p-1")]), shown) == "clarification_needed"
    assert decide(Coverage(specific=True, items=[item(None)]), shown) == "not_found"
    assert decide(Coverage(specific=True, items=[item("b/p-9")]), shown) == "not_found"  # not shown: not trusted
    assert decide(Coverage(specific=True, items=[]), shown) == "not_found"
    assert decide(Coverage(specific=True, items=[item(None), item("[a/p-2]")]), shown) == "answered"
    row = RunRow(id="q", type="B", expected_status="answered", gold=["a/p-1"], status="not_found", cited=[],
                 retrieved=list(shown), answer="", seconds=0)
    assert apply(row, Coverage(specific=True, items=[item("a/p-1")])).cited == []
    assert apply(row.model_copy(update={"status": "answered", "cited": ["a/p-1"]}), Coverage(specific=True, items=[item(None)])).status == "not_found"
    print("ok")


if __name__ == "__main__":
    cmd, args = sys.argv[1], [a for a in sys.argv[2:] if a != "--dry"]
    if cmd == "test":
        selftest()
    elif cmd == "run":
        run(args[0], args[1], "--dry" in sys.argv)
    else:
        report(args[0], args[1], args[2], args[3] if len(args) > 3 else None)
