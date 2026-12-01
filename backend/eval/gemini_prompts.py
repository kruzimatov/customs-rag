"""R79: Decide and answer prompts for Gemini models (eval only; the app's prompts stay in app/prompts.py).

R78 showed gemini-3.8-flash refusing answerable questions: 7 of 12 at Decide (verdict not_in_context, no IDs, gold shown
in 5), 5 of 12 at the answer step (found=false even after Decide picked gold). These variants loosen both refusals.
Examples are invented; nothing comes from golden questions.
"""
from app import prompts

DECIDE = prompts.DECIDE.replace(
    """   For each, give the IDs of every shown пункт that states exactly this thing for the user's case. A пункт on a related
   topic, a neighbouring rule, or a general rule that does not name the asked thing does not count: leave ids empty.""",
    """   For each, give the IDs of every shown пункт that states this thing for the user's case. A general rule counts when
   the user's case falls under it, even if it uses other words than the question; a пункт that answers part of the
   thing counts too. Leave ids empty only when no shown пункт states anything about this thing.""",
).replace(
    """- "Какая пошлина на ввоз жирафов?" with пункты on general duty rules, none naming this product: not_in_context.""",
    """- "Какая пошлина на ввоз жирафов?" with пункты on general duty rules, none naming this product: not_in_context.
- "Нужна ли лицензия на ввоз жирафов?" with a пункт requiring a licence for all live wild animals: sufficient,
  items [лицензия: that пункт], because the user's case falls under the general rule.""",
)

ANSWER = prompts.ANSWER.format(cite_rule=prompts.CITE_RULE, found_rule="""- These пункты were already checked: together they \
answer the question. Always set found=true and write the answer from them. If they cover only part of the question, \
answer that part.""")


def apply() -> None:
    """Swap the Gemini variants into the running graph (Decide prompt, answer system prompt)."""
    from app import graph

    assert DECIDE != prompts.DECIDE, "DECIDE anchor text changed in app/prompts.py"
    graph.prompts.DECIDE = DECIDE
    graph.answer_system = lambda decided=False: ANSWER  # generate runs only after Decide picked пункты


def test() -> None:
    assert DECIDE != prompts.DECIDE and "жирафов" in DECIDE and "found=true" in ANSWER and "{" not in ANSWER
    print("ok")


def run(out: str, final: str, base: str, arm: str, limit: str | None = None) -> None:
    """eval.score run with fixed context from BASE; arm "tuned" uses these prompts, "app" the app's."""
    from eval import score

    if arm == "tuned":
        apply()
    score.run(out, final, limit=limit, fixed=base)


def flash_llm():
    """The answer endpoint (ANSWER_MODEL at ANSWER_BASE_URL) as a plain chat model."""
    from app import graph

    return graph.answer_llm


def cached_rewrites(path: str = "eval/.llm-cache.sqlite") -> dict[tuple[str, str], list]:
    """Message lists the saved runs sent to the rewrite step, keyed by (user turns joined, rewritten question).
    Multi-turn lists hold the earlier answers too, so flash can be given the exact input gpt-4.1-mini saw."""
    import sqlite3

    from langchain_core.load import loads
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
    from langchain_core.outputs import ChatGeneration

    db = sqlite3.connect(path)
    rows = db.execute("SELECT prompt, answer FROM llm WHERE prompt LIKE ?", (f"%{prompts.REWRITE[:40]}%",)).fetchall()
    out = {}
    for prompt, answer in rows:
        messages = loads(prompt, allowed_objects=[SystemMessage, HumanMessage, AIMessage])
        parsed = loads(answer, allowed_objects=[ChatGeneration, AIMessage])[0].message.additional_kwargs.get("parsed") or {}
        turns = "\n".join(m.content for m in messages if isinstance(m, HumanMessage))
        out[turns, parsed.get("question")] = messages
    return out


def rewrite_check(base: str, out: str) -> None:
    """R82: flash rewrite on every dev item, given the exact messages the saved gpt-4.1-mini rewrite saw (from the LLM
    cache, earlier answers included); saved rewrite (BASE row.question) beside it. Items with no cached input fall back
    to user turns only and are counted."""
    import json

    from langchain_core.messages import HumanMessage, SystemMessage

    from app.state import Rewrite
    from eval.models import FinalItem, load
    from eval.score import RunRow

    saved = {r.id: r for r in load(base, RunRow)}
    cached = cached_rewrites()
    model = flash_llm().with_structured_output(Rewrite).with_retry(stop_after_attempt=6, wait_exponential_jitter=True)
    missing = 0
    with open(out, "w", encoding="utf-8") as f:
        for item in load("eval/golden/dev.jsonl", FinalItem):
            if item.id not in saved:
                continue
            messages = cached.get(("\n".join(item.turns), saved[item.id].question))
            missing += messages is None
            r = model.invoke(messages or [SystemMessage(prompts.REWRITE), *map(HumanMessage, item.turns)])
            f.write(json.dumps({"id": item.id, "type": saved[item.id].type, "turns": item.turns, "base": saved[item.id].question,
                                "flash": r.question, "clarification": r.clarification, "same_input": messages is not None},
                               ensure_ascii=False) + "\n")
            f.flush()
    print(f"{missing} items had no cached rewrite input (user turns only)")


if __name__ == "__main__":
    import sys

    {"test": test, "run": run, "rewrite": rewrite_check}[sys.argv[1]](*sys.argv[2:])
