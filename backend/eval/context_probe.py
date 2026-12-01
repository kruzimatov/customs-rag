"""R101: cost probe for contextual retrieval and doc2query (flash, 50 random chunks, seed 101).

  python -m eval.context_probe run     prints measured tokens per call and the outputs for a few chunks

Contextual: act title + heading path + up to NEAR_CHARS of the same section's other пункты + the chunk, prompt
eval/prompts.CONTEXT. Doc2query: the chunk alone, prompt eval/prompts.DOC2QUERY. Output saved in OUT for a look.
"""
import json
import os
import random
import sys
from pathlib import Path

from eval.prompts import CONTEXT, DOC2QUERY

OUT, N, SEED, NEAR_CHARS, MODEL = Path("eval/context-probe.json"), 50, 101, 4000, "gemini-3.8-flash"


def section(cid: str) -> str:
    return cid.split("#")[0].rsplit("/", 1)[0]


def run() -> None:
    from openai import OpenAI

    from app.db import pool

    client = OpenAI(api_key=os.environ["GEMINI_API_KEY"], timeout=60,
                    base_url="https://generativelanguage.googleapis.com/v1beta/openai/")
    with pool.connection() as c:
        ids = [r[0] for r in c.execute("SELECT id FROM chunks ORDER BY id")]
        pick = random.Random(SEED).sample(ids, N)
        rows = []
        for cid in pick:
            text, = c.execute("SELECT text FROM chunks WHERE id = %s", (cid,)).fetchone()
            lex = cid.split("/")[0].removeprefix("lex-")
            title = (c.execute("SELECT title FROM documents WHERE lex_id = %s", (lex,)).fetchone() or [""])[0]
            near = "\n".join(t for i, t in c.execute("SELECT id, text FROM chunks WHERE id LIKE %s AND id <> %s ORDER BY id",
                                                     (section(cid) + "/%", cid)))[:NEAR_CHARS]
            ctx_in = f"Акт: {title}\n\nСоседние пункты раздела:\n{near}\n\nПункт:\n{text}"
            out = {}
            for name, system, user in (("context", CONTEXT, ctx_in), ("doc2query", DOC2QUERY, text)):
                r = client.chat.completions.create(model=MODEL, temperature=0,
                                                   messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
                out[name] = {"text": r.choices[0].message.content.strip(), "in": r.usage.prompt_tokens, "out": r.usage.completion_tokens}
            rows.append({"id": cid, **out})
            OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    for name in ("context", "doc2query"):
        i = sum(r[name]["in"] for r in rows) / len(rows)
        o = sum(r[name]["out"] for r in rows) / len(rows)
        print(f"{name}: {i:.0f} input + {o:.0f} output tokens per chunk; for 17,207 chunks: {i * 17207 / 1e6:.2f}M in, {o * 17207 / 1e6:.2f}M out")
    for r in rows[:3]:
        print(f"\n{r['id']}\n  CONTEXT: {r['context']['text']}\n  QUESTIONS: {r['doc2query']['text']}")


if __name__ == "__main__":
    run() if sys.argv[1] == "run" else None
