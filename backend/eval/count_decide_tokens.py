"""Exact Gemini input-token count for two saved fixed-context Decide prompts.

Calls only Gemini's countTokens endpoint. It never generates an answer.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app import config
from app.graph import context
from app.rag import embed_gemini
from eval.gemini_prompts import DECIDE as BASELINE
from eval.models import RunRow, load
from eval.settings import MODEL_PRICES

RUN = Path("eval/score-dev-fixed12-flash-tuned.jsonl")
OUTPUT = Path("reports/decide-token-count-r143.json")
OUTPUT_TOKENS_PER_CALL = 320  # planned ceiling for a structured Decide response, not an observed token count

CONDITIONAL = BASELINE.replace(
    """c) If the answer differs between cases and the user did not say which case is theirs (for example personal or
   commercial use, type of goods, import, export or transit, customs regime, value or weight): verdict ambiguous_query.
   First read the question and the conversation again: if they state or clearly imply the case, use that case. If every
   case has the same answer, it is not ambiguous. Never ask about cases the пункты do not distinguish. For
   ambiguous_query set clarification to one short question in Russian naming the cases to choose from.""",
    """c) If the answer differs between cases and the user did not say which case is theirs, first check whether shown
   пункты state the outcome for every material case. If they do, verdict sufficient: select every provision needed for
   those labelled conditions. Use ambiguous_query only when an unstated fact changes the result and at least one needed
   branch cannot be answered from the shown пункты. Never ask about cases the пункты do not distinguish. For
   ambiguous_query set clarification to one short question in Russian naming the cases to choose from.""",
).replace(
    '- "Какие сроки при транзите?" with the same пункты: sufficient, items [срок при транзите: the transit пункт].',
    """- "Какие сроки при транзите?" with the same пункты: sufficient, items [срок при транзите: the transit пункт].
- "Как хранить товар?" with one пункт stating 5 days for refrigerated storage and another stating 20 days for dry
  storage: sufficient, with both IDs, because the answer can state both conditions.
- "Как хранить товар?" with a shown rule only for refrigerated storage and no rule for dry storage: ambiguous_query.""",
)


def task(row: RunRow) -> str:
    from app.retrieval import fetch_documents

    docs = fetch_documents(row.retrieved[:config.TOP_K], row.pieces)
    return f"Пункты:\n{context(docs)}\n\nВопрос: {row.question}"


def count(prompt: str, user: str) -> int:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.ANSWER_MODEL}:countTokens"
    body = {
        "generateContentRequest": {
            "model": f"models/{config.ANSWER_MODEL}",
            "systemInstruction": {"parts": [{"text": prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
        }
    }
    request = urllib.request.Request(
        url,
        json.dumps(body).encode(),
        {"Content-Type": "application/json", "x-goog-api-key": embed_gemini._key()},
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=config.CHAT_TIMEOUT) as response:
                return int(json.load(response)["totalTokens"])
        except urllib.error.HTTPError as error:
            if error.code == 400:
                raise RuntimeError(error.read().decode()) from error
            if error.code not in (429, 500, 503) or attempt == 3:
                raise
            time.sleep(2**attempt)
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    raise RuntimeError("unreachable")


def arm(name: str, prompt: str, tasks: dict[str, str]) -> dict[str, object]:
    with ThreadPoolExecutor(max_workers=12) as workers:
        tokens = dict(zip(tasks, workers.map(lambda item: count(prompt, item), tasks.values()), strict=True))
    price_in, price_out = MODEL_PRICES[config.ANSWER_MODEL]
    input_tokens = sum(tokens.values())
    output_cap = len(tokens) * OUTPUT_TOKENS_PER_CALL
    return {
        "input_tokens": input_tokens,
        "input_cost_usd": input_tokens * price_in / 1_000_000,
        "output_token_cap": output_cap,
        "output_cost_cap_usd": output_cap * price_out / 1_000_000,
        "total_cost_cap_usd": input_tokens * price_in / 1_000_000 + output_cap * price_out / 1_000_000,
        "per_item_tokens": tokens,
    }


def main() -> None:
    rows = load(RUN, RunRow)
    assert all(row.question and len(row.retrieved) >= config.TOP_K for row in rows)
    assert all(word not in CONDITIONAL.lower() for word in ("ядерн", "игруш", "пломб", "шкур", "картоф"))
    tasks = {row.id: task(row) for row in rows}
    names = {"baseline": BASELINE, "conditional": CONDITIONAL}
    chosen = sys.argv[1:] or list(names)
    if set(chosen) - names.keys():
        raise ValueError("usage: python -m eval.count_decide_tokens [baseline] [conditional]")
    result = {"items": len(rows), "model": config.ANSWER_MODEL}
    for name in chosen:
        result[name] = arm(name, names[name], tasks)
        item = result[name]
        print(f"{name}: {item['input_tokens']} input tokens, ${item['input_cost_usd']:.6f} input; "
              f"{item['output_token_cap']} output-token cap, ${item['total_cost_cap_usd']:.6f} total cap", flush=True)
    suffix = "-" + "-".join(chosen) if len(chosen) == 1 else ""
    OUTPUT.with_name(f"{OUTPUT.stem}{suffix}{OUTPUT.suffix}").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
