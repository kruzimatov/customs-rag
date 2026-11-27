"""R104: end-to-end dev run on fixed context with no OpenAI calls (flash Decide and answer, tuned prompts).

  ANSWER_MODEL=gemini-3.8-flash ANSWER_BASE_URL=... ANSWER_API_KEY_ENV=GEMINI_API_KEY OPENAI_API_KEY=sk-invalid \
  python -m eval.e2_run OUT.jsonl FIXED.jsonl [GOLDEN.jsonl]

The rewrite node returns the saved rewrite of FIXED's row for the item's last user turn (same in both arms, so only
the shown пункты differ); earlier turns of multi-turn items keep their own text and get no search (empty context), so
nothing calls OpenAI. Items whose last turn has no saved rewrite are counted and run on their own text.
"""
import sys

from eval.models import FinalItem, RunRow, load

GOLDEN = "eval/golden/dev.jsonl"


def main(out: str, fixed: str, golden: str = GOLDEN) -> None:
    from app import graph
    from eval import gemini_prompts, score

    rows = {r.id: r for r in load(fixed, RunRow)}
    saved = {i.turns[-1]: rows[i.id] for i in load(golden, FinalItem) if i.id in rows and rows[i.id].question}
    missing = [0]

    def rewrite(state):
        last = state["messages"][-1].content
        row = saved.get(last)
        if row is None:
            missing[0] += 1
        clarify = bool(row and row.route[1:2] == ["clarify"])
        return {"question": row.question if row else last, "clarification": "" if not clarify else row.answer,
                "answer": [], "selected": [], "feedback": "", "attempts": 0}

    graph.rewrite = rewrite
    real = score.FixedContext.__call__
    score.FixedContext.__call__ = lambda self, q: real(self, q) if q in self.rows else ([], [])
    gemini_prompts.run(out, golden, fixed, "tuned")
    print(f"last turns without a saved rewrite: {missing[0]} (earlier turns of multi-turn items are expected here)")


if __name__ == "__main__":
    main(*sys.argv[1:])
