"""R72 extras, offline: (A) right act, wrong пункт? (B) how many words the question shares with its gold.

  python -m eval.act_split acts RUN.jsonl     act recall, пункт recall given the act was hit, wrong-act share:
                                              RUN candidates (30) and top 12, and eval/rank-dev-full.jsonl full / 30 / 12
  python -m eval.act_split overlap            question vs gold text: stem Jaccard and TF-IDF cosine (stems = first 5
                                              letters), per type, and against gold@30 of the rank cache
  python -m eval.act_split test               offline self-check
"""
import re
import statistics
import sys
from collections.abc import Callable

from eval.act_quota import GOLDEN, RANKS, RankRow, parts, texts
from eval.models import FinalItem, RunRow, load
from eval.stats import estimate

STEM = 5


def act(pid: str) -> str:
    return pid.split("/")[0]


def act_recall(gold: list[str], ids: list[str]) -> float:
    acts = {act(g) for g in gold}
    return len(acts & {act(i) for i in ids}) / len(acts)


def punkt_given_act(gold: list[str], ids: list[str]) -> float | None:
    """Gold пункты found / gold пункты whose act is in the list; None when no gold act is in the list."""
    hit = {act(i) for i in ids}
    reachable = [g for g in gold if act(g) in hit]
    return len(set(reachable) & set(ids)) / len(reachable) if reachable else None


def wrong_act(gold: list[str], ids: list[str]) -> float:
    """Share of listed пункты from acts with no gold."""
    acts = {act(g) for g in gold}
    return sum(act(i) not in acts for i in ids) / len(ids) if ids else 0.0


def show(label: str, rows: list, lists: Callable[[object], list[str]]) -> None:
    print(f"\n{label}")
    for name, part in parts(rows):
        g = [r.group for r in part]
        cond = [(v, r.group) for r in part if (v := punkt_given_act(r.gold, lists(r))) is not None]
        print(f" {name}\n  act recall       {estimate([act_recall(r.gold, lists(r)) for r in part], g)}"
              f"\n  пункт | act hit  {estimate([v for v, _ in cond], [x for _, x in cond])}"
              f"\n  wrong-act share  {estimate([wrong_act(r.gold, lists(r)) for r in part], g)}")


def acts(run: str) -> None:
    group = {i.id: i.group for i in load(GOLDEN, FinalItem)}
    runs = [RankRow(id=r.id, group=group[r.id], type=r.type, gold=r.gold, ranked=[]) for r in load(run, RunRow) if r.gold]
    by_id = {r.id: r for r in load(run, RunRow)}
    show(f"{run}: candidates", runs, lambda r: by_id[r.id].candidates)
    show(f"{run}: top 12 shown", runs, lambda r: by_id[r.id].retrieved[:12])
    ranks = load(RANKS, RankRow)
    for k in (None, 30, 12):
        show(f"rank cache: {'full ranked pool' if k is None else f'top {k}'}", ranks, lambda r, k=k: [x.id for x in r.ranked][:k])


def stems(text: str) -> list[str]:
    return [w[:STEM] for w in re.findall(r"\w+", text.lower()) if len(w) > 2 and not w.isdigit()]


def jaccard(a: list[str], b: list[str]) -> float:
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 0.0


def spearman(x: list[float], y: list[float]) -> float:
    from scipy.stats import spearmanr

    return float(spearmanr(x, y).statistic)


def overlap() -> None:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    from app.db import pool

    items = [i for i in load(GOLDEN, FinalItem) if i.citations]
    gold = {i.id: [c.split("#")[0] for c in i.citations] for i in items}
    text = texts({c for g in gold.values() for c in g})
    with pool.connection() as conn:
        corpus = [t for (t,) in conn.execute("SELECT text FROM chunks")]
    tfidf = TfidfVectorizer(analyzer=stems, sublinear_tf=True).fit(corpus)
    q = [" ".join(i.turns) for i in items]
    g = [" ".join(text.get(c, "") for c in gold[i.id]) for i in items]
    missing = sum(c not in text for cs in gold.values() for c in cs)
    cos = cosine_similarity(tfidf.transform(q), tfidf.transform(g)).diagonal().tolist()
    jac = [jaccard(stems(a), stems(b)) for a, b in zip(q, g)]
    print(f"{len(items)} dev items with gold; {missing} gold IDs without text; question = all turns")
    for name, vals in (("TF-IDF cosine", cos), ("stem Jaccard", jac)):
        print(f"\n{name}: mean {statistics.mean(vals):.3f}, median {statistics.median(vals):.3f}")
        for t in sorted({i.type for i in items}):
            v = [x for x, i in zip(vals, items) if i.type == t]
            print(f"  type {t} (n={len(v)}): mean {statistics.mean(v):.3f}, median {statistics.median(v):.3f}")
    ranks = {r.id: r for r in load(RANKS, RankRow)} if RANKS.exists() else {}
    pairs = [(c, len(set(r.gold) & {x.id for x in r.ranked[:30]}) / len(r.gold))
             for c, i in zip(cos, items) if (r := ranks.get(i.id))]
    if pairs:
        xs, ys = zip(*sorted(pairs))
        third = len(xs) // 3
        print(f"\ncosine vs base gold@30 on {len(pairs)} ranked items: Spearman {spearman(xs, ys):+.3f}")
        for label, s in (("low third", slice(0, third)), ("mid third", slice(third, 2 * third)), ("high third", slice(2 * third, None))):
            print(f"  {label}: cosine {statistics.mean(xs[s]):.3f}, gold@30 {statistics.mean(ys[s]):.3f}")


def test() -> None:
    gold = ["a/p-1", "a/p-2", "b/p-1"]
    assert act_recall(gold, ["a/p-9", "c/p-1"]) == 0.5
    assert punkt_given_act(gold, ["a/p-1", "c/p-1"]) == 0.5
    assert punkt_given_act(gold, ["c/p-1"]) is None
    assert wrong_act(gold, ["a/p-1", "c/p-1", "c/p-2", "b/p-3"]) == 0.5
    assert stems("Таможенной декларации 12 и ДТС") == ["тамож", "декла", "дтс"]
    assert jaccard(["a", "b"], ["b", "c"]) == 1 / 3
    print("ok")


if __name__ == "__main__":
    {"acts": acts, "overlap": overlap, "test": test}[sys.argv[1]](*sys.argv[2:])
