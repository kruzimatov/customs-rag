"""Tools for building the golden dataset. No API calls: reads md_files/ and the local Postgres.

  python -m eval.golden_tools show 4587239           every пункт of a document with its citation ID
  python -m eval.golden_tools search WORDS...        top 10 keyword hits over the whole corpus
  python -m eval.golden_tools candidates RAW.jsonl   writes RAW.candidates.md for the judge
  python -m eval.golden_tools check RAW.jsonl        format, IDs, wording overlap, duplicates
  python -m eval.golden_tools review RAW JUDGED      writes review/<batch>.html for the human check
  python -m eval.golden_tools finalize RAW JUDGED REVIEWED   applies reviewer decisions, writes final/<batch>.jsonl
  python -m eval.golden_tools plan OUT.jsonl A=61 B=41 ...   seed пункт and type per item, documents weighted by sqrt(size)
  python -m eval.golden_tools test                   self-check
"""
import html
import json
import math
import random
import re
import sys
from pathlib import Path

from app.db import pool
from app.retrieval import _or_query
from ingest.chunker import chunk_file

CORPUS = Path("md_files")
WHOLE_DOC_MAX = 60  # larger documents: only the пункты around each seed
NEAR = 5
KEYWORD_TOP = 8
HIT_MAX = 800
OVERLAP_MAX = 0.6
SIMILAR_MIN = 0.8
STATUS = {**dict.fromkeys("ABCDEH", "answered"), "F": "not_found", "G": "clarification_needed"}
FIELDS = ("id", "type", "persona", "noise", "turns", "expected_status", "reference_answer", "citations", "seed")

KEYWORD = """
SELECT id, path, text FROM chunks, {fn}('russian', %s) q
WHERE tsv @@ q ORDER BY ts_rank_cd(tsv, q, 1) DESC LIMIT %s
"""


def _load(path):
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def _citation(chunk_id):
    return chunk_id.split("#")[0]  # pieces of one long пункт share one citation


def document(lex_id):
    """Citable пункты of one document in reading order: [(citation, path, text, inferred)]."""
    lex_id = lex_id.removeprefix("lex-")
    with pool.connection() as conn:
        row = conn.execute("SELECT file FROM documents WHERE lex_id = %s", (lex_id,)).fetchone()
    if not row:
        sys.exit(f"unknown document {lex_id}")
    merged = {}
    for c in chunk_file(CORPUS / row[0])[1]:
        cid = _citation(c["id"])
        if cid in merged:
            merged[cid][1] += "\n" + c["text"]
        else:
            merged[cid] = [c["path"], c["text"], c["inferred"]]
    return [(cid, *rest) for cid, rest in merged.items()]


def show(lex_id):
    with pool.connection() as conn:
        title, form, status, date, by = conn.execute(
            "SELECT title, form, status, entry_into_force, adopted_by FROM documents WHERE lex_id = %s",
            (lex_id.removeprefix("lex-"),)).fetchone()
    print(f"# lex-{lex_id.removeprefix('lex-')}: {title}\nform: {form}; status: {status}; in force from: {date}; adopted by: {by}\n")
    for cid, path, text, inferred in document(lex_id):
        print(f"## {cid}{' [inferred]' if inferred else ''}\n{path}\n{text}\n")


def keyword(conn, text, k):
    """All-words hits first, then any-word hits. Any-word ranking alone lets long tables bury short exact пункты."""
    hits = {}
    for fn, q in (("plainto_tsquery", text), ("to_tsquery", _or_query(text))):
        for cid, path, t in conn.execute(KEYWORD.format(fn=fn), (q, k)):
            hits.setdefault(_citation(cid), (path, t))
    return list(hits.items())[:k]


def search(*words):
    with pool.connection() as conn:
        for cid, (path, text) in keyword(conn, " ".join(words), 10):
            print(f"## {cid}\n{path[-150:]}\n{text[:300]}\n")


def _cut(text):
    return text if len(text) <= HIT_MAX else text[:HIT_MAX] + " [...]"


def _block(cid, path, text):
    return f"## {cid}\n{path[-150:]}\n{text}\n\n"


def candidates(raw):
    """Seed-document пункты once, in full, at the top; then per item its keyword hits, cut."""
    docs, shared, items = {}, {}, []
    for it in _load(raw):
        own = []
        for lex in sorted({s.split("/")[0] for s in it["seed"]}):
            pts = docs.setdefault(lex, document(lex))
            ids = [p[0] for p in pts]
            keep = range(len(pts)) if len(pts) <= WHOLE_DOC_MAX else sorted(
                {j for s in it["seed"] if s in ids
                 for j in range(max(0, ids.index(s) - NEAR), min(len(pts), ids.index(s) + NEAR + 1))})
            for j in keep:
                shared[pts[j][0]] = pts[j][1:3]
                own.append(pts[j][0])
        hits = {}
        with pool.connection() as conn:
            for text in (" ".join(it["turns"]), it["reference_answer"]):
                for cid, (path, t) in keyword(conn, text, KEYWORD_TOP):
                    if cid not in own:
                        hits.setdefault(cid, (path, _cut(t)))
        items.append(f"# {it['id']}\n\nSeed-document пункты (text at the top): {', '.join(own) or 'none'}\n\n"
                     + "".join(_block(cid, *v) for cid, v in hits.items()))
    dest = Path(raw).with_suffix(".candidates.md")
    dest.write_text("# Seed documents\n\n" + "".join(_block(cid, *v) for cid, v in shared.items()) + "".join(items),
                    encoding="utf-8")
    print(f"{dest}: {len(items)} items, {len(shared)} seed-document пункты, "
          f"{sum(i.count(chr(10) + '## ') for i in items)} keyword hits")


def _words(text):
    # ponytail: 5-letter prefix as a crude Russian stem; swap for a real stemmer if overlap misfires
    return {w[:5] for w in re.findall(r"\w+", text.lower()) if len(w) > 3}


def overlap(question, source):
    q = _words(question)
    return len(q & _words(source)) / len(q) if q else 0.0


def similar(a, b):
    a, b = _words(a), _words(b)
    return bool(a | b) and len(a & b) / len(a | b) >= SIMILAR_MIN


def check(raw):
    items = _load(raw)
    others = [" ".join(it["turns"]) for f in Path(raw).parent.glob("*.jsonl")
              if f != Path(raw) for it in _load(f)]
    ids = {c for it in items for c in it.get("citations", []) + it.get("seed", [])}
    with pool.connection() as conn:
        texts = {}
        for cid, text in conn.execute("SELECT id, text FROM chunks WHERE split_part(id, '#', 1) = ANY(%s)", (list(ids),)):
            texts[_citation(cid)] = texts.get(_citation(cid), "") + " " + text
    bad, done = 0, []
    for it in items:
        missing = [f for f in FIELDS if f not in it]
        if missing:
            print(f"{it.get('id')}  missing {', '.join(missing)}")
            bad += 1
            continue
        t, q = it["type"], " ".join(it["turns"])
        errs = [f"unknown ID {c}" for c in it["citations"] + it["seed"] if c not in texts]
        if t not in STATUS:
            errs.append(f"type {t}")
        elif it["expected_status"] != STATUS[t]:
            errs.append("status does not match type")
        if t in ("F", "G") and it["citations"]:
            errs.append("F/G must have no citations")
        if t in STATUS and t not in ("F", "G") and not it["citations"]:
            errs.append("no citations")
        if (t == "H") != (len(it["turns"]) == 2):
            errs.append("turns: H needs 2, others 1")
        ov = overlap(q, " ".join(texts.get(s, "") for s in it["seed"]))
        if ov > OVERLAP_MAX:
            errs.append(f"copies the law ({ov:.0%})")
        if any(similar(q, o) for o in done + others):
            errs.append("near-duplicate question")
        done.append(q)
        bad += bool(errs)
        print(f"{it['id']}  {t}  overlap {ov:.0%}  {'; '.join(errs) or 'ok'}")
    print(f"{len(items)} items, {bad} with problems")
    return bad


TYPES = {"A": "one пункт", "B": "several пункты", "C": "several documents", "D": "number", "E": "procedure",
         "F": "not in documents", "G": "ambiguous", "H": "follow-up"}

REVIEW_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Review {batch}</title><style>
:root {{ --bg:#0a0a0f; --bg2:#12121a; --bd:#2a2a3e; --t:#e8e8f0; --t2:#a0a0b8; --ok:#43e97b; --no:#ff6584; --ac:#6c63ff; }}
@media (prefers-color-scheme: light) {{ :root {{ --bg:#f6f6fa; --bg2:#fff; --bd:#dcdce6; --t:#1a1a2e; --t2:#555570; --ok:#1a9e50; --no:#d0345a; --ac:#5048e0; }} }}
body {{ background:var(--bg); color:var(--t); font:15px/1.55 -apple-system,Inter,sans-serif; margin:0; padding:16px; }}
main {{ max-width:900px; margin:0 auto; }} h1 {{ font-size:1.4rem; }}
.item {{ background:var(--bg2); border:1px solid var(--bd); border-radius:10px; padding:16px; margin:16px 0; }}
.meta {{ color:var(--t2); font-size:.85rem; }} .q {{ border-left:3px solid var(--ac); padding:4px 12px; margin:10px 0; }}
.pass {{ color:var(--ok); font-weight:700; }} .fail {{ color:var(--no); font-weight:700; }}
details {{ margin:6px 0; }} summary {{ cursor:pointer; font-family:monospace; font-size:.85rem; }}
pre {{ white-space:pre-wrap; font-size:.8rem; color:var(--t2); }}
button {{ font:inherit; padding:8px 14px; border-radius:6px; border:1px solid var(--bd); background:var(--bg); color:var(--t); cursor:pointer; min-height:40px; }}
button:focus-visible, input:focus-visible {{ outline:2px solid var(--ac); }}
button.on[data-m=agree] {{ background:var(--ok); color:#000; }} button.on[data-m=disagree] {{ background:var(--no); color:#fff; }}
input {{ font:inherit; width:100%; box-sizing:border-box; padding:8px; margin-top:8px; border-radius:6px; border:1px solid var(--bd); background:var(--bg); color:var(--t); }}
#bar {{ position:sticky; bottom:0; background:var(--bg2); border:1px solid var(--bd); border-radius:10px; padding:10px; display:flex; gap:10px; align-items:center; flex-wrap:wrap; }}
textarea {{ width:100%; height:120px; display:none; }}
</style></head><body><main><h1>Review {batch}</h1>
<p class="meta">Mark each item, then press Copy marks and paste the result into the chat. Marks are kept in this browser if you reload.</p>
{items}
<div id="bar"><button id="copy">Copy marks</button><span id="count" class="meta"></span><textarea id="out" aria-label="Marks"></textarea></div>
</main><script>
const key = "review-{batch}"; let marks = {{}};
try {{ marks = JSON.parse(localStorage.getItem(key)) || {{}}; }} catch (e) {{}}
const save = () => {{ try {{ localStorage.setItem(key, JSON.stringify(marks)); }} catch (e) {{}} draw(); }};
function draw() {{
  document.querySelectorAll(".item").forEach(el => {{
    const m = marks[el.id] || {{}};
    el.querySelectorAll("button").forEach(b => b.classList.toggle("on", b.dataset.m === m.mark));
    el.querySelector("input").value = m.note || "";
  }});
  document.getElementById("count").textContent = Object.values(marks).filter(m => m.mark).length + " of {n} marked";
}}
document.querySelectorAll(".item").forEach(el => {{
  el.querySelectorAll("button").forEach(b => b.onclick = () => {{ marks[el.id] = {{...marks[el.id], mark: b.dataset.m}}; save(); }});
  el.querySelector("input").oninput = e => {{ marks[el.id] = {{...marks[el.id], note: e.target.value}}; save(); }};
}});
document.getElementById("copy").onclick = async () => {{
  const text = [...document.querySelectorAll(".item")].map(el => {{
    const m = marks[el.id] || {{}}; return el.id + " " + (m.mark || "unmarked") + (m.note ? ": " + m.note : "");
  }}).join("\\n");
  const out = document.getElementById("out"); out.value = text;
  try {{ await navigator.clipboard.writeText(text); document.getElementById("count").textContent = "Copied"; }}
  catch (e) {{ out.style.display = "block"; out.select(); }}
}};
draw();
</script></body></html>"""


def review(raw, judged):
    """HTML sheet for the human check: item, judge verdict, cited text, agree/disagree buttons."""
    e = html.escape
    verdicts = {v["id"]: v for v in _load(judged)}
    items = _load(raw)
    ids = {c for v in verdicts.values() for c in v["citations"]}
    with pool.connection() as conn:
        texts = {}
        for cid, text in conn.execute("SELECT id, text FROM chunks WHERE split_part(id, '#', 1) = ANY(%s)", (list(ids),)):
            texts[_citation(cid)] = texts.get(_citation(cid), "") + text
    cards = []
    for it in items:
        v = verdicts.get(it["id"], {"verdict": "missing", "failed": [], "reason": "", "citations": [], "added": [], "removed": []})
        changes = " ".join([f"+{c}" for c in v["added"]] + [f"-{c}" for c in v["removed"]])
        cards.append(
            f'<section class="item" id="{e(it["id"])}"><div class="meta">{e(it["id"])} · type {e(it["type"])} '
            f'({TYPES.get(it["type"], "?")}) · {e(it["persona"])} {e(", ".join(it["noise"]))}</div>'
            + "".join(f'<div class="q">{e(t)}</div>' for t in it["turns"])
            + f'<p><b>Expected:</b> {e(it["expected_status"])}<br><b>Answer:</b> {e(it["reference_answer"])}</p>'
            f'<p><b>Judge:</b> <span class="{e(v["verdict"])}">{e(v["verdict"])}</span> {e(", ".join(v["failed"]))} '
            f'{e(v["reason"])}{"<br><b>Citation changes:</b> " + e(changes) if changes else ""}</p>'
            + "".join(f'<details><summary>{e(c)}</summary><pre>{e(texts.get(c, "(not found)"))}</pre></details>'
                      for c in v["citations"])
            + '<button data-m="agree">Agree</button> <button data-m="disagree">Disagree</button>'
            '<input placeholder="Why (optional)" aria-label="Note"></section>')
    dest = Path(raw).parent.parent / "review" / f"{Path(raw).stem}.html"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(REVIEW_PAGE.format(batch=e(Path(raw).stem), items="\n".join(cards), n=len(items)), encoding="utf-8")
    print(dest)


def finalize(raw, judged, reviewed):
    """Apply the reviewer's decisions; write final/<batch>.jsonl; print judge-reviewer agreement."""
    verdicts = {v["id"]: v for v in _load(judged)}
    decisions = {r["id"]: r for r in _load(reviewed)}
    out, count = [], {"keep": 0, "fix": 0, "drop": 0}
    for it in _load(raw):
        v, r = verdicts[it["id"]], decisions[it["id"]]
        count[r["decision"]] += 1
        if r["decision"] == "drop":
            continue
        item = {**it, "citations": v["citations"], **(r.get("changes") or {})}
        item["group"] = "+".join(sorted({c.split("/")[0] for c in item["citations"] or item["seed"]}))
        item["provenance"] = {"judge": v["verdict"], "judge_failed": v["failed"],
                              "reviewer": r["decision"], "reviewer_reason": r.get("reason", "")}
        out.append(item)
    cited = {c for i in out for c in i["citations"]}
    with pool.connection() as conn:
        known = {_citation(r[0]) for r in conn.execute(
            "SELECT id FROM chunks WHERE split_part(id, '#', 1) = ANY(%s)", (list(cited),))}
    if cited - known:
        sys.exit(f"unknown citation IDs, nothing written: {sorted(cited - known)}")
    dest = Path(raw).parent.parent / "final" / Path(raw).name
    dest.parent.mkdir(exist_ok=True)
    dest.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in out), encoding="utf-8")
    agree = sum(r["judge_agrees"] for r in decisions.values())
    print(f"{dest}: kept {count['keep']}, fixed {count['fix']}, dropped {count['drop']}; "
          f"judge agreement {agree}/{len(decisions)} = {agree / len(decisions):.0%}")


def plan(out, *quotas, batch_size=25, rng_seed=3):
    """Spread new seeds over unused documents in proportion to sqrt(пункт count); skip repealed and ended documents."""
    golden = Path(out).parent
    used = {s.split("/")[0] for f in golden.glob("raw/*.jsonl") for i in _load(f) for s in i["seed"]}
    issues = (golden / "prompts" / "known_issues.md").read_text(encoding="utf-8")
    table = issues.split("## Ended")[1].split("## Conflicts")[0]
    ended = set(re.findall(r"lex-\d+", "".join(re.findall(r"^\| ([^|]*)\|", table, re.M))))  # first column only
    with pool.connection() as conn:
        ids = [f"lex-{r[0]}" for r in conn.execute("SELECT lex_id FROM documents WHERE status <> 'repealed' ORDER BY lex_id")]
    docs = {d: [c for c, _, _, inferred in document(d) if not inferred] for d in sorted(set(ids) - used - ended)}
    docs = {d: p for d, p in docs.items() if p}
    types = [t for q in quotas for t in q.split("=")[0] * int(q.split("=")[1])]
    rng = random.Random(rng_seed)
    weight = {d: math.sqrt(len(p)) for d, p in docs.items()}
    share = {d: len(types) * w / sum(weight.values()) for d, w in weight.items()}
    count = {d: int(s) for d, s in share.items()}
    for d in sorted(share, key=lambda d: share[d] - count[d], reverse=True)[:len(types) - sum(count.values())]:
        count[d] += 1  # largest remainder
    seeds = [(d, s) for d in docs for s in rng.sample(docs[d], min(count[d], len(docs[d])))]
    rng.shuffle(types)
    multi = [i for i, (d, _) in enumerate(seeds) if len(docs[d]) > 1]
    for i, (d, _) in enumerate(seeds):  # B and E need a document with several пункты
        if types[i] in "BE" and len(docs[d]) == 1:
            j = next(j for j in multi if types[j] not in "BE")
            types[i], types[j] = types[j], types[i]
    rows, b, n = [], 1, 0
    for d in docs:
        mine = [(s, types[i]) for i, (dd, s) in enumerate(seeds) if dd == d]
        if n and n + len(mine) > batch_size:
            b, n = b + 1, 0
        rows += [{"batch": b, "lex_id": d, "seed": s, "type": t} for s, t in mine]
        n += len(mine)
    Path(out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"{out}: {len(rows)} items, {len({r['lex_id'] for r in rows})} documents, {b} batches; "
          f"skipped {len(used)} used, {len(ended)} ended")


def selftest():
    assert overlap("груз из Казахстана", "Груз из Казахстана перевозится") == 1.0
    assert overlap("сколько стоит штраф", "транзитная перевозка") == 0.0
    assert similar("Как оформить транзит фуры?", "как оформить транзит фуры")
    assert not similar("Как оформить транзит фуры?", "Какой штраф за просрочку декларации?")
    assert document("4587239")[1][0] == "lex-4587239/main/p-1"
    print("ok")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    if cmd == "show":
        show(*args)
    elif cmd == "candidates":
        candidates(*args)
    elif cmd == "check":
        sys.exit(1 if check(*args) else 0)
    elif cmd == "search":
        search(*args)
    elif cmd == "review":
        review(*args)
    elif cmd == "finalize":
        finalize(*args)
    elif cmd == "plan":
        plan(*args)
    elif cmd == "test":
        selftest()
    else:
        print(__doc__)
