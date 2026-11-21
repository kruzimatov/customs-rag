"""Gap search for questions whose answer spans several acts: a judge names what the shown пункты do not state,
each gap is searched on its own, and its best new пункты join the shown ones. Additive: nothing shown is replaced.

Measured as a switch (GAP_SEARCH, off) with eval/gap_search.py before it may run in the app.
"""
from itertools import zip_longest

from langchain_core.messages import HumanMessage, SystemMessage

from app import config, prompts
from app.state import Gaps


def find_gaps(llm, question: str, listing: str) -> list[str]:
    """Up to GAP_QUERIES search queries in Russian, one per asked thing the пункты do not state; [] when nothing is missing."""
    g = llm.with_structured_output(Gaps).invoke([SystemMessage(prompts.GAPS), HumanMessage(f"Вопрос: {question}\n\nПункты:\n{listing}")])
    return list(dict.fromkeys(q.strip() for q in g.queries if q.strip()))[: config.GAP_QUERIES]


def fill(shown: list[str], found: list[list[str]], per_query: int, look: int, cap: int) -> list[str]:
    """IDs to add: from each gap's ranked list, `per_query` of its first `look` new пункты, unseen acts first;
    taken one per gap in turn so no gap starves the others, at most `cap` in all."""
    act = lambda i: i.split("/")[0]
    seen_acts, taken = {act(i) for i in shown}, set(shown)
    picks = []
    for ids in found:
        new = [i for i in dict.fromkeys(ids) if i not in taken][:look]
        picks.append(sorted(new, key=lambda i: act(i) in seen_acts)[:per_query])  # stable sort keeps search order within
        taken |= set(picks[-1])
    return [i for row in zip_longest(*picks) for i in row if i][:cap]
