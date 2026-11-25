# Handoff 25 Nov 2026: Gemini experiments (branch exp/gemini)

Read with AGENTS.md and docs/RAG_RESEARCH.md (R77, R78). Nothing on exp/gemini is committed yet.

## Journey so far (owner's summary, F1 numbers as the owner gave them)
1. Baseline with OpenAI text-embedding-3-small: 0.29.
2. text-embedding-3-large: 0.47.
3. top_k 8 to 12: over 0.53.
4. gpt-4.1-mini to gpt-4.1 as answer model, plus a small gap search and the Decide step: 0.637 on test, over 0.701 on val.

Owner's direction (25 Nov): try gemini-embedding-2 (exists in the API, 8,192-token input, so no piece averaging),
and a simpler retriever with Gemini search and little or no reranker (no Modal). gemini-4-carbon later, not now.
Main fixes still belong to the first steps: chunking, multi-act search, Decide, embeddings, similarity search.

## Done
- R77 Gemini embeddings (gemini-embedding-001, column chunks.embedding_gemini, all 17,207 rows, app does not use it).
  With cross-encoder: pooled dev+val @12 +0.014 (CI -0.013 to +0.041), not kept.
  Search only, no cross-encoder: Gemini beats OpenAI by +0.153 @12 (CI +0.103 to +0.204); Gemini alone is level with OpenAI + cross-encoder.
  Open design choice: Gemini with no reranker, or Gemini + reranker. Not tested end to end.
- R78 gemini-3.8-flash as Decide/answer model, val 65, fixed context: F1 0.627 vs gpt-4.1 0.714 (-0.087), status 0.769 vs 0.938. Dropped.
  Cause: over-caution (7 refusals at Decide, 5 at answer step), no parse problems.
- R79: loosened flash prompts in eval/gemini_prompts.py (invented examples only).
  Dev, all 190 questions (115 groups), tuned vs app prompts: status 0.779 -> 0.847, +0.068 (CI +0.028 to +0.109);
  F1 0.648 -> 0.677, +0.029 (CI -0.001 to +0.059); recall +0.033 (CI +0.003 to +0.064); precision +0.021 (not lower).
  Wrong statuses 42 -> 29; wrong not_found on answerable 28 -> 15. Dev cost about $1.90 Google.
  Val 65 (61 groups), tuned flash vs saved gpt-4.1: F1 0.737 vs 0.714, +0.023 (CI -0.036 to +0.083); precision 0.824 vs 0.804;
  recall 0.720 vs 0.678; status 0.923 vs 0.938. Wrong statuses 5 vs 4. Level with gpt-4.1. Full note: R79 in docs/RAG_RESEARCH.md.

## Files (uncommitted)
- app/config.py, app/graph.py: R78 switch ANSWER_BASE_URL / ANSWER_API_KEY_ENV (OpenAI-compatible endpoint for answer_llm).
- eval/settings.py: prices for gemini-3.8-flash, gemini-4-carbon.
- eval/gemini_embed.py, eval/gemini_prompts.py, eval/rank-*-gemini.jsonl, eval/rank-val-openai.jsonl,
  eval/score-val-fixed12-flash38.jsonl, eval/score-dev-fixed12-flash-{app,tuned}.jsonl.
- docs/RAG_RESEARCH.md: R77, R78 written; R79 not yet.

## Run commands (no OpenAI spend: fake OpenAI key, Gemini key from .env)
```
export OPENAI_API_KEY=sk-invalid ANSWER_MODEL=gemini-3.8-flash ANSWER_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/ ANSWER_API_KEY_ENV=GEMINI_API_KEY
python -m eval.gemini_prompts run OUT.jsonl ITEMS.jsonl BASE.jsonl app|tuned
```
- Dev: ITEMS = 190 single-turn dev items, BASE = eval/score-dev-decide-strict-mini.jsonl (score-dev-k12 misses the rewrite cache and falls back to paid search).
- Val: ITEMS = 65 single-turn val items, BASE = eval/score-val-fixed12-decide-41.jsonl (saved gpt-4.1 answers, compare against it).
- score.run resumes: rows already in OUT are skipped.
- The items files were in the session scratchpad; rebuild from eval/golden/{dev,val}.jsonl, single-turn items only, matching the ids in BASE.

## Next
1. Dev done (above).
2. Val done: tuned flash level with gpt-4.1. R79 written.
3. Waiting on owner: "go embedding-2" (gemini-embedding-2 re-embed, ~$1.20, new column embedding_gemini2, offline gold@k check);
   decide whether tuned flash goes into the app (needs an end-to-end run with real search). Carbon later, not now.
4. If the Gemini answer track is dropped, delete the R78 switch.
5. Rotate the Gemini key after the tests (it was printed once in local tool output).
