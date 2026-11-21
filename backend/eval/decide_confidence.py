"""Decide confidence check: does the probability Decide gives its own verdict separate questions it should not answer
(F not in documents, G ask back) from answerable ones? If it does, a gate on it can stop confident-looking wrong answers.

  python -m eval.decide_confidence run RUN.jsonl OUT.jsonl [--dry]   paid unless --dry: one Decide call per question on the
                                                                     12 пункты RUN showed (no search, no answer step)
  python -m eval.decide_confidence run RUN.jsonl OUT.jsonl --sample N  same, on every F/G question plus N answerable ones
  python -m eval.decide_confidence report OUT.jsonl                  offline: AUC and what each gate threshold would do
  python -m eval.decide_confidence verdicts OUT.jsonl [BASE.jsonl]   offline: verdicts per expected status, BASE side by side
  python -m eval.decide_confidence test                              offline self-check

Model: ANSWER_MODEL (set gpt-4.1-mini for the cheap check). Prompt: prompts.DECIDE_RULES[DECIDE_RULE], as the app sends it.
"""
import math
import random
import sys
from pathlib import Path

from pydantic import BaseModel

from app import config, prompts
from eval.models import FinalItem, RunRow, load

GOLDEN = Path(__file__).parent / "golden" / "dev.jsonl"
SEED = 13
THRESHOLDS = (0.5, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.999)


class Confidence(BaseModel):
    id: str
    type: str
    expected_status: str
    verdict: str
    named: int  # shown пункты Decide named
    p_verdict: float | None = None  # probability of the first token of the verdict value


def verdict_prob(tokens: list[tuple[str, float]]) -> float:
    """Probability of the first token after '"verdict":"' in the model's JSON, from (token, logprob) pairs; nan if absent."""
    text = ""
    for tok, lp in tokens:
        if text.replace(" ", "").endswith('"verdict":"'):
            return math.exp(lp)
        text += tok
    return float("nan")


def auc(pos: list[float], neg: list[float]) -> float:
    """Chance a random positive scores above a random negative (ties count half)."""
    pairs = [(p > n) + 0.5 * (p == n) for p in pos for n in neg]
    return sum(pairs) / len(pairs) if pairs else float("nan")


def doubt(c: Confidence) -> float:
    """How unsure Decide is that the question is answerable: 1 - P(sufficient) when it said sufficient, else 1."""
    return 1 - c.p_verdict if c.verdict == "sufficient" else 1.0


def run(run_path, out, dry=False, sample=None):
    """Questions already in OUT are skipped, so an interrupted run resumes."""
    from langchain_core.messages import HumanMessage, SystemMessage

    from app.graph import context
    from app.retrieval import fetch_documents
    from app.state import Decision

    done = {c.id for c in load(out, Confidence)} if Path(out).exists() else set()
    status = {g.id: g.expected_status for g in load(GOLDEN, FinalItem)}  # run rows can carry a stale label
    rows = [r.model_copy(update={"expected_status": status[r.id]}) for r in load(run_path, RunRow)
            if r.question and r.retrieved and r.id in status]
    if sample is not None:  # every F/G question plus a seeded sample of answerable ones
        stop = [r for r in rows if r.expected_status != "answered"]
        go = sorted((r for r in rows if r.expected_status == "answered"), key=lambda r: r.id)
        rows = stop + random.Random(SEED).sample(go, min(sample, len(go)))
    rows = [r for r in rows if r.id not in done]
    system = prompts.DECIDE_RULES[config.DECIDE_RULE]
    task = lambda r: f"Пункты:\n{context(fetch_documents(r.retrieved[:config.TOP_K], r.pieces))}\n\nВопрос: {r.question}"
    if dry:
        import tiktoken

        enc = tiktoken.get_encoding("o200k_base")
        tokens = sum(len(enc.encode(system + task(r))) for r in rows)
        price_in, price_out = config.MODEL_PRICES.get(config.ANSWER_MODEL, (config.CHAT_PRICE_INPUT, config.CHAT_PRICE_OUTPUT))
        print(f"{len(rows)} questions, {tokens} input tokens on {config.ANSWER_MODEL}: about ${tokens * price_in / 1e6:.2f}"
              f" plus up to ${len(rows) * 300 * price_out / 1e6:.2f} output")
        return
    from langchain_openai import ChatOpenAI

    from eval.score import TokenUsage

    usage = TokenUsage()
    reasoning = config.ANSWER_MODEL.startswith(("o", "gpt-5"))  # reasoning models: no temperature, no logprobs; p_verdict stays nan
    extra = {} if reasoning else {"temperature": 0, "logprobs": True}
    llm = ChatOpenAI(model=config.ANSWER_MODEL, timeout=config.CHAT_TIMEOUT * (3 if reasoning else 1), callbacks=[usage], **extra)
    decide = llm.with_structured_output(Decision, include_raw=True)
    for r in rows:
        out_ = decide.invoke([SystemMessage(system), HumanMessage(task(r))])
        d, raw = out_["parsed"], out_["raw"]
        tokens = [(t["token"], t["logprob"]) for t in (raw.response_metadata.get("logprobs") or {}).get("content", [])]
        c = Confidence(id=r.id, type=r.type, expected_status=r.expected_status, verdict=d.verdict,
                       named=len({i for item in d.items for i in item.ids}), p_verdict=verdict_prob(tokens))
        with open(out, "a", encoding="utf-8") as f:
            f.write(c.model_dump_json() + "\n")
    print(f"{len(rows)} questions: {usage.input} input + {usage.output} output tokens = ${usage.cost:.4f}")


def verdicts(out, base=None):
    """Verdict counts per expected status; with BASE, the same questions in another run side by side."""
    runs = [(out, {c.id: c for c in load(out, Confidence)})]
    if base:
        b = {c.id: c for c in load(base, Confidence)}
        runs.append((base, b))
        runs[0] = (out, {i: c for i, c in runs[0][1].items() if i in b})
    status = {g.id: g.expected_status for g in load(GOLDEN, FinalItem)}
    right = {"answered": "sufficient", "not_found": "not_in_context", "clarification_needed": "ambiguous_query"}
    for name, cs in runs:
        print(f"{name}: {len(cs)} questions")
        for exp, want in right.items():
            got = [c.verdict for i, c in cs.items() if status[i] == exp]
            print(f"  {exp:<21} {len(got):>3}  right {got.count(want):>3}  said sufficient {got.count('sufficient'):>3}")


def report(out):
    rows = [c for c in load(out, Confidence) if c.p_verdict is not None and not math.isnan(c.p_verdict)]
    stop = [c for c in rows if c.expected_status != "answered"]  # F and G: should not be answered
    go = [c for c in rows if c.expected_status == "answered"]
    print(f"{len(rows)} questions ({len(stop)} F/G, {len(go)} answerable); verdict sufficient: "
          f"F/G {sum(c.verdict == 'sufficient' for c in stop)}, answerable {sum(c.verdict == 'sufficient' for c in go)}")
    print(f"AUC of doubt, F/G vs answerable: {auc([doubt(c) for c in stop], [doubt(c) for c in go]):.3f}")
    said = lambda cs: [c for c in cs if c.verdict == "sufficient"]
    print(f"  among 'sufficient' only: {auc([doubt(c) for c in said(stop)], [doubt(c) for c in said(go)]):.3f}")
    print("gate: hold a 'sufficient' verdict when P < t   F/G caught (of said sufficient) | answerable held (of said sufficient)")
    for t in THRESHOLDS:
        held = lambda cs: sum(c.p_verdict < t for c in said(cs))
        print(f"  t={t:<6} {held(stop):>3} of {len(said(stop)):<3} | {held(go):>3} of {len(said(go))}")


def selftest():
    toks = [('{"', 0.0), ("verdict", 0.0), ('":"', 0.0), ("suff", math.log(0.9)), ("icient", 0.0)]
    assert abs(verdict_prob(toks) - 0.9) < 1e-9
    assert math.isnan(verdict_prob([("x", 0.0)]))
    assert auc([0.9, 0.8], [0.1, 0.8]) == (1 + 1 + 1 + 0.5) / 4
    c = lambda v, p: Confidence(id="i", type="F", expected_status="not_found", verdict=v, named=1, p_verdict=p)
    assert doubt(c("sufficient", 0.7)) == 1 - 0.7 and doubt(c("not_in_context", 0.99)) == 1.0
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    n = int(args[args.index("--sample") + 1]) if "--sample" in args else None
    args = [a for a in args if a != "--dry" and a != "--sample" and a != str(n)]
    commands = {"run": lambda *a: run(*a, dry="--dry" in sys.argv, sample=n), "report": report, "verdicts": verdicts,
                "test": selftest}
    commands[cmd](*args) if cmd in commands else print(__doc__)
