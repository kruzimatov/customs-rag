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


if __name__ == "__main__":
    import sys

    {"test": test, "run": run}[sys.argv[1]](*sys.argv[2:])
