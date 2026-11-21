"""Gap search check: does a "what is missing" judge plus one search per gap bring the gold of multi-act questions
into the context? Search only, no answers. Same code as the app's GAP_SEARCH switch (app/rag/gaps.py).

  python -m eval.gap_search run RUN.jsonl OUT.json [--dry] --embed   RUN gives each question and the 12 пункты it showed;
                                                                     paid unless --dry: one mini call per question and one
                                                                     embedding per gap query. Cross-encoder runs on Modal.
  python -m eval.gap_search report OUT.json                          offline: gold in the 12 vs the 12 plus additions,
                                                                     multi-act and single-act control apart, paired
  python -m eval.gap_search test                                     offline self-check

Items: every dev question whose gold spans 2+ acts, plus GAP_CONTROL single-act ones (fixed seed) to count false gaps.
The judge reads each пункт's first RERANK_CHARS characters; the app shows it the cross-encoder's best window instead.
"""
import json
import random
import sys
from pathlib import Path

from app import config, prompts
from eval import settings
from eval.models import FinalItem, RunRow, load
from eval.stages import multi_act, recall
from eval.stats import estimate, paired

GOLDEN = Path(__file__).parent / "golden" / "dev.jsonl"
SEED = 13


def items(rows: list[RunRow]) -> list[RunRow]:
    """Multi-act questions, then a seeded sample of single-act ones; only rows with gold, a question and shown пункты."""
    rows = sorted((r for r in rows if r.gold and r.question and r.retrieved), key=lambda r: r.id)
    multi = [r for r in rows if multi_act(r)]
    single = [r for r in rows if not multi_act(r)]
    return multi + random.Random(SEED).sample(single, min(settings.GAP_CONTROL, len(single)))


def run(run_path, out, dry=False):
    """Questions already in OUT are skipped, so an interrupted run resumes."""
    from app.graph import listing
    from app.retrieval import fetch_documents

    done = json.loads(Path(out).read_text()) if Path(out).exists() else {}
    rows = [r for r in items(load(run_path, RunRow)) if r.id not in done]
    shown = {r.id: fetch_documents(r.retrieved[:config.TOP_K], r.pieces) for r in rows}
    task = lambda r: f"Вопрос: {r.question}\n\nПункты:\n{listing(shown[r.id])}"
    if dry:
        import tiktoken

        enc = tiktoken.get_encoding("o200k_base")
        tokens = sum(len(enc.encode(prompts.GAPS + task(r))) for r in rows)
        cost = (tokens * settings.CHAT_PRICE_INPUT + len(rows) * config.GAP_OUT_TOKENS * settings.CHAT_PRICE_OUTPUT) / 1e6
        print(f"{len(rows)} questions ({sum(map(multi_act, rows))} multi-act), {tokens} input tokens,"
              f" at most {len(rows) * config.GAP_OUT_TOKENS} output: at most ${cost:.2f} plus under $0.01 of embeddings")
        return
    from langchain_core.globals import set_llm_cache
    from langchain_openai import ChatOpenAI

    from app.rag import gaps
    from app.retrieval import documents, rank, search
    from eval.score import CACHE, SqliteCache, TokenUsage
    from eval.tune_retrieval import _vectors

    set_llm_cache(SqliteCache(CACHE))
    usage = TokenUsage()
    llm = ChatOpenAI(model=config.CHAT_MODEL, temperature=0, timeout=config.CHAT_TIMEOUT,
                     max_tokens=config.GAP_OUT_TOKENS, callbacks=[usage])
    queries = {r.id: gaps.find_gaps(llm, r.question, listing(shown[r.id])) for r in rows}
    vectors = _vectors([q for qs in queries.values() for q in qs])
    top = lambda q: [d.metadata["id"] for d in documents(rank(q, search(q, vectors[q])), config.RERANK_POOL)]
    for r in rows:
        base = [d.metadata["id"] for d in shown[r.id]]
        found = [top(q) for q in queries[r.id]]
        added = gaps.fill(base, found, config.GAP_PER_QUERY, config.GAP_LOOK, config.GAP_MAX_ADD)
        done[r.id] = {"queries": queries[r.id], "base": base, "added": added, "found": found}
        Path(out).write_text(json.dumps(done, ensure_ascii=False))
    print(f"{len(rows)} questions: {usage.input} input + {usage.output} output chat tokens = ${usage.cost:.4f}")


def report(out):
    gold = {i.id: i for i in load(GOLDEN, FinalItem)}
    done = json.loads(Path(out).read_text())
    acts = lambda ids: {i.split("/")[0] for i in ids}
    for name, many in (("2+ acts", True), ("1 act (control)", False)):
        ids = sorted(i for i in done if (len(acts(gold[i].citations)) > 1) == many)
        if not ids:
            continue
        g = [gold[i].group for i in ids]
        base = [recall(gold[i].citations, done[i]["base"]) for i in ids]
        new = [recall(gold[i].citations, done[i]["base"] + done[i]["added"]) for i in ids]
        added = sum(len(done[i]["added"]) for i in ids) / len(ids)
        wrong = sum(len(set(done[i]["added"]) - set(gold[i].citations)) for i in ids) / len(ids)
        asked = sum(bool(done[i]["queries"]) for i in ids)
        new_acts = sum(len(acts(gold[i].citations) & (acts(done[i]["added"]) - acts(done[i]["base"]))) for i in ids)
        print(f"{name}: {len(ids)} questions, judge found gaps in {asked}, added {added:.2f} пункты per question"
              f" ({wrong:.2f} not gold), gold acts newly reached {new_acts}\n"
              f"  gold kept, 12          {estimate(base, g)}\n  gold kept, 12 + added  {estimate(new, g)}\n"
              f"  added vs 12:           {paired(new, base, g)}")


def selftest():
    from app.rag.gaps import fill

    shown = ["a/p-1", "a/p-2"]
    assert fill(shown, [["a/p-1", "a/p-3", "b/p-1", "b/p-2"]], 2, 5, 4) == ["b/p-1", "b/p-2"]  # unseen act first
    assert fill(shown, [["a/p-3", "b/p-1"], ["c/p-1", "c/p-2"]], 2, 5, 3) == ["b/p-1", "c/p-1", "a/p-3"]  # gaps take turns
    assert fill(shown, [["a/p-3", "a/p-4", "a/p-5", "b/p-9"]], 1, 3, 4) == ["a/p-3"]  # only the first `look` new ones
    assert fill(shown, [["b/p-1"], ["b/p-1", "c/p-1"]], 1, 5, 4) == ["b/p-1", "c/p-1"]  # a later gap skips earlier picks
    assert fill(shown, [], 2, 5, 4) == []
    row = lambda i, gold: RunRow(id=i, type="B", expected_status="answered", gold=gold, status="answered", cited=[],
                                 retrieved=["x"], answer="", seconds=0, question="q")
    picked = items([row("m", ["a/p-1", "b/p-1"]), row("s", ["a/p-1"]), row("e", [])])
    assert [r.id for r in picked] == ["m", "s"]
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    args = [a for a in args if a not in ("--dry", "--embed")]
    commands = {"run": lambda *a: run(*a, dry="--dry" in sys.argv), "report": report, "test": selftest}
    commands[cmd](*args) if cmd in commands else print(__doc__)
