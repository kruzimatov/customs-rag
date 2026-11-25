"""R75: how the cross-encoder slices long пункты. Fixed 1,500-character windows (today) vs sentence-packed vs semantic pieces.

  python -m eval.semantic_windows run      dev items of eval/rank-dev-full.jsonl: same search, cross-encoder on Modal, once per
                                           arm; scores cached per (question, text) in eval/.rerank-cache.json, so pieces that
                                           do not change between arms are scored once. Semantic arm embeds sentences with
                                           bge-m3 on Modal. Output: eval/semantic-windows-dev.jsonl
  python -m eval.semantic_windows report   paired gold@12 and @30 vs fixed windows, clustered by group
  python -m eval.semantic_windows test     offline self-check

Only the reranker's slices change; search, citations and the vector side stay as they are. No OpenAI call.
Keep rule, set before the run: gold@12 +0.01 or more with CI above 0, and gold@30 CI lower bound above -0.01.
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from pydantic import BaseModel

from app import config
from eval.act_quota import RANKS, VECTORS, WORKERS, RankRow, multi, share
from eval.models import FinalItem, load
from eval.stats import estimate, paired

OUT = Path(__file__).parent / "semantic-windows-dev.jsonl"
CACHE = Path(__file__).parent / ".rerank-cache.json"
SENTENCE = re.compile(r"(?<=[.;:!?])\s+|\n+")
SEM_MODEL, SEM_QUANTILE, SEM_MIN = "BAAI/bge-m3", 0.25, 300  # cut at the weakest quarter of sentence links, pieces of 300+ chars
ARMS = ("sentence", "semantic")


class ArmRow(BaseModel):
    id: str
    arm: str
    ranked: list[str]


def sentences(text: str) -> list[str]:
    return [s for s in SENTENCE.split(text) if s.strip()]


def pack(parts: list[str], size: int) -> list[str]:
    """Consecutive parts joined into pieces of at most `size` characters; a part longer than that is cut into fixed slices."""
    out, cur = [], ""
    for p in parts:
        if len(p) > size:
            out += [cur] if cur else []
            out += [p[i : i + size] for i in range(0, len(p), size)]
            cur = ""
        elif cur and len(cur) + 1 + len(p) > size:
            out.append(cur)
            cur = p
        else:
            cur = f"{cur} {p}" if cur else p
    return out + ([cur] if cur else [])


def by_sentence(text: str, size: int) -> list[str]:
    return [text] if size <= 0 or len(text) <= size else pack(sentences(text), size)


def by_meaning(text: str, size: int, vectors: dict[str, np.ndarray]) -> list[str]:
    """Sentences grouped where neighbours stay similar; a new group starts at the weakest links (bottom quarter) once the
    group has SEM_MIN characters. A group longer than `size` is re-packed by sentence, so no piece outgrows today's window."""
    if size <= 0 or len(text) <= size:
        return [text]
    sents = sentences(text)
    if len(sents) < 3:
        return pack(sents, size)
    sims = [float(vectors[a] @ vectors[b]) for a, b in zip(sents, sents[1:])]
    cut = np.quantile(sims, SEM_QUANTILE)
    groups, cur = [], sents[0]
    for s, sim in zip(sents[1:], sims):
        if sim <= cut and len(cur) >= SEM_MIN:
            groups.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}"
    return [p for g in groups + [cur] for p in (pack(sentences(g), size) if len(g) > size else [g])]


def _cached_scores(cache: dict[str, float], original):
    """rerank.scores with a per-(question, text) cache; only unseen texts go to Modal."""
    def scores(question: str, texts: list[str]) -> list[float]:
        todo = list(dict.fromkeys(t for t in texts if f"{question}\x00{t}" not in cache))
        if todo:
            cache.update({f"{question}\x00{t}": s for t, s in zip(todo, original(question, todo))})
        return [cache[f"{question}\x00{t}"] for t in texts]
    return scores


def _sentence_vectors(texts: list[str]) -> dict[str, np.ndarray]:
    import modal

    sents = sorted({s for t in texts if len(t) > config.RERANK_WINDOW_CHARS for s in sentences(t)})
    print(f"embedding {len(sents)} sentences of long пункты with {SEM_MODEL} on Modal")
    remote = modal.Cls.from_name(config.MODAL_EMBED_APP, "Embedder")(model=SEM_MODEL, max_length=512)
    vecs = [v for i in range(0, len(sents), 2000) for v in remote.encode.remote(sents[i : i + 2000], config.EMBED_BATCH)]
    return dict(zip(sents, np.asarray(vecs, dtype=np.float32)))


def run() -> None:
    from app import retrieval
    from app.rag import rerank

    rows = load(RANKS, RankRow)
    turns = {i.id: i.turns[-1] for i in load(Path(__file__).parent / "golden" / "dev.jsonl", FinalItem)}
    cache = json.loads(VECTORS.read_text())
    key = f"{config.EMBED_MODEL}:{config.EMBED_DIMENSIONS}"
    hits = {r.id: retrieval.search(turns[r.id], np.array(cache[f"{key}|{turns[r.id]}"])) for r in rows}
    scores = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    rerank.scores = _cached_scores(scores, rerank.scores)
    done = {(a.id, a.arm) for a in load(OUT, ArmRow)} if OUT.exists() else set()
    vectors = _sentence_vectors([h.text for hs in hits.values() for h in hs]) if any(
        (r.id, "semantic") not in done for r in rows) else {}
    split = {"fixed": retrieval.windows, "sentence": by_sentence, "semantic": lambda t, s: by_meaning(t, s, vectors)}
    with OUT.open("a", encoding="utf-8") as out:
        for arm in ("fixed", *ARMS):
            retrieval.windows = split[arm]
            todo = [r for r in rows if (r.id, arm) not in done]
            with ThreadPoolExecutor(WORKERS) as ex:
                for r, ranked in zip(todo, ex.map(lambda r: retrieval.rank(turns[r.id], hits[r.id]), todo)):
                    out.write(ArmRow(id=r.id, arm=arm, ranked=list(dict.fromkeys(h.citation for h in ranked))).model_dump_json() + "\n")
                    out.flush()
            CACHE.write_text(json.dumps(scores))
            print(f"{arm}: {len(todo)} questions ranked; {len(scores)} cached scores")


def report() -> None:
    rows = load(RANKS, RankRow)
    arms: dict[str, dict[str, list[str]]] = {}
    for a in load(OUT, ArmRow):
        arms.setdefault(a.arm, {})[a.id] = a.ranked
    base = arms["fixed"]
    same = sum(base[r.id] == [x.id for x in r.ranked] for r in rows)
    print(f"{len(rows)} items, {len({r.group for r in rows})} groups; fixed arm equals the R72 rank cache on {same}")
    parts = [("all", rows), ("multi-act", [r for r in rows if multi(r)]), ("single-act", [r for r in rows if not multi(r)])]
    for arm in ("fixed", *ARMS):
        print(f"\n{arm}")
        for k in (12, 30):
            for name, part in parts:
                a = [share(r.gold, arms[arm][r.id][:k]) for r in part]
                line = f"  @{k} {name:<11}{estimate(a, [r.group for r in part])}"
                if arm != "fixed":
                    d = paired(a, [share(r.gold, base[r.id][:k]) for r in part], [r.group for r in part])
                    line += f"\n  {'':<15}vs fixed {d.mean:+.3f} (CI {d.ci[0]:+.3f} to {d.ci[1]:+.3f})"
                print(line)


def test() -> None:
    assert sentences("Первое. Второе; третье\nчетвёртое") == ["Первое.", "Второе;", "третье", "четвёртое"]
    assert pack(["aa", "bb", "cc"], 5) == ["aa bb", "cc"]
    assert pack(["a" * 7, "b"], 5) == ["aaaaa", "aa", "b"]
    assert by_sentence("short", 1500) == ["short"]
    text = "Альфа один. Альфа два. Бета один. Бета два."
    vec = {"Альфа один.": np.array([1.0, 0]), "Альфа два.": np.array([1.0, 0]), "Бета один.": np.array([0, 1.0]),
           "Бета два.": np.array([0, 1.0])}
    global SEM_MIN
    SEM_MIN = 1
    assert by_meaning(text, 30, vec) == ["Альфа один. Альфа два.", "Бета один. Бета два."]
    cache: dict[str, float] = {}
    calls = []
    s = _cached_scores(cache, lambda q, ts: calls.append(ts) or [float(len(t)) for t in ts])
    assert s("q", ["ab", "c", "ab"]) == [2.0, 1.0, 2.0] and s("q", ["c", "dddd"]) == [1.0, 4.0] and calls == [["ab", "c"], ["dddd"]]
    print("ok")


if __name__ == "__main__":
    {"run": run, "report": report, "test": test}[sys.argv[1]]()
