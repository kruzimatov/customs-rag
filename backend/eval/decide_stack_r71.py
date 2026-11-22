"""R71 screen: gpt-4.1 Decide only, today's 12 vs DECIDE_STACK, on 61 questions where the stack adds gold, 20 answerable
where it adds none, 20 that expect not found or ask back (seeded). Saves after every call, resumes from OUT.
  python decide_stack.py OUT --dry | run | report"""
import json, os, random, sys
import openai
from pathlib import Path

from app import config, graph, prompts
from app.retrieval import fetch_documents
from eval.models import RunRow, load
from eval.score import CACHE, SqliteCache, TokenUsage, settings

OUT, MODE = sys.argv[1], sys.argv[2]
RUNS = ["eval/score-dev-decide-strict-mini.jsonl", "eval/score-val-fixed12-decide-41.jsonl"]
rows = {r.id: r for f in RUNS for r in load(f, RunRow)}
top = lambda r: fetch_documents(r.retrieved[:config.TOP_K], r.pieces)
arms = {"12": top, "stack": lambda r: (t := top(r)) + graph.stack_documents(t, r.candidates)}

def pick():
    gain, same, nogold = [], [], []
    for r in rows.values():
        if r.expected_status != "answered" or not r.gold:
            nogold.append(r.id); continue
        g = set(r.gold); docs = arms["stack"](r)
        (gain if len(g & {d.metadata["id"] for d in docs}) > len(g & set(r.retrieved[:config.TOP_K])) else same).append(r.id)
    rng = random.Random(71)
    return {"gain": sorted(gain), "same": rng.sample(sorted(same), 20), "nogold": rng.sample(sorted(nogold), 20)}

SETS = Path(OUT).with_suffix(".sets.json")
if not SETS.exists(): SETS.write_text(json.dumps(pick()))
sets = json.loads(SETS.read_text())
ids = [i for s in sets.values() for i in s]

if MODE == "dry":
    import tiktoken
    enc = tiktoken.get_encoding("o200k_base"); pin, pout = settings.MODEL_PRICES[config.ANSWER_MODEL]
    for a, f in arms.items():
        n = sum(len(enc.encode(prompts.DECIDE + f"Пункты:\n{graph.context(f(rows[i]))}\n\nВопрос: {rows[i].question}")) for i in ids)
        print(f"{a:<5}: {len(ids)} questions, {n} input tokens: ${n * pin / 1e6:.2f} + about ${len(ids) * 250 * pout / 1e6:.2f} output")
    print({k: len(v) for k, v in sets.items()})

elif MODE == "run":
    from langchain_core.globals import set_llm_cache
    from langchain_openai import ChatOpenAI
    set_llm_cache(SqliteCache(CACHE)); usage = TokenUsage()
    graph.answer_llm = ChatOpenAI(model=config.ANSWER_MODEL, temperature=0, timeout=config.CHAT_TIMEOUT, callbacks=[usage])
    done = {(o["id"], o["arm"]) for o in map(json.loads, open(OUT))} if Path(OUT).exists() else set()
    try:
        for i in ids:
            for a, f in arms.items():
                if (i, a) in done or a not in os.environ.get("ARMS", "12,stack").split(","): continue
                try:
                    out = graph.decide({"question": rows[i].question, "docs": f(rows[i])})
                except openai.AuthenticationError:  # cache check with a fake key: a miss would be a paid call
                    print("not cached:", i, a); continue
                with open(OUT, "a") as fh:
                    fh.write(json.dumps({"id": i, "arm": a, **out}, ensure_ascii=False) + "\n")
    finally:
        print(f"{usage.input} in + {usage.output} out tokens on {config.ANSWER_MODEL}: ${usage.cost:.2f}")

elif MODE == "report":
    res = {(o["id"], o["arm"]): o for o in map(json.loads, open(OUT))}
    status = lambda o: "clarification_needed" if o["clarification"] else "answered" if o["selected"] else "not_found"
    for name, s in sets.items():
        s = [i for i in s if (i, "12") in res and (i, "stack") in res]
        print(f"\n{name}: {len(s)} questions")
        for a in arms:
            gold_picked = sum(len(set(rows[i].gold) & set(res[i, a]["selected"])) for i in s)
            noise = sum(len(set(res[i, a]["selected"]) - set(rows[i].gold)) for i in s) / max(len(s), 1)
            wrong = sum(status(res[i, a]) != rows[i].expected_status for i in s)
            print(f"  {a:<5} gold picked {gold_picked:3d} | non-gold picked per question {noise:.2f} | wrong status {wrong}")
        if name == "gain":
            added = {i: set(rows[i].gold) & {d.metadata["id"] for d in arms["stack"](rows[i])} - set(rows[i].retrieved[:config.TOP_K]) for i in s}
            got = sum(len(added[i] & set(res[i, "stack"]["selected"])) for i in s)
            print(f"  added gold picked under stack: {got} of {sum(map(len, added.values()))}")
