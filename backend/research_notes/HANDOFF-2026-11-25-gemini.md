# Handoff: Gemini track, state at 25 Nov 2026 13:30

For the next Claude or any agent. Read this whole file first, then `AGENTS.md` (project rules), then
`docs/RAG_RESEARCH.md` from R77 to the end. Continue from "Next steps" below. Do not redo finished rounds.

## 1. How to work with this owner (rules that must not be broken)
- Talk in English. No em dashes in any text.
- Never print or show the contents of `.env` (it holds the OpenAI and Gemini keys).
- OpenAI spend: none without an explicit "yes". Eval runs set `OPENAI_API_KEY=sk-invalid` so a slip fails instead of paying.
- Google (Gemini) spend is approved by the owner for this track; announce a cost estimate first, cap $3 per round.
  Tiny probes (under about $0.05) just run.
- Do the follow-on steps of an approved task without asking again. Ask before real paid runs and irreversible steps.
- Commit only when the owner says "commit"; push only on "push". No AI attribution lines in commits.
- Test split (`eval/golden/test.jsonl`) is frozen: never read, tune or run on it without approval. Tune on dev, confirm on val.
- Prompts: examples must be invented; nothing from golden questions.
- Every number reported must be measured. Paired comparisons use `eval.stats.paired`, clustered by golden `group`.
- After every finished step, update this handoff file before reporting.
- Owner reports to a mentor; give short, honest, measured summaries.

## 2. Where things are
- Code: repo on branch `exp/gemini` (pushed once at commit "R77 Gemini embeddings measured, R78 flash answer switch,
  R79 flash prompts level with gpt-4.1 on val"). `main` is untouched by the Gemini work.
- Uncommitted on `exp/gemini` now: `eval/gemini_embed.py` (embedding-2 switch), `eval/gemini_prompts.py` (rewrite check),
  `eval/rank-{dev,val}-gemini2.jsonl`, `docs/RAG_RESEARCH.md` (R79, R80 to R83 notes), this file, `research_notes/handoff-data/`.
- Research log: `docs/RAG_RESEARCH.md`, rounds R77 to R83 at the end.
- Claude Docs (open with the docs tools, never web-fetch):
  - Architecture decision report (the "new structure" doc, main doc for the mentor):
    https://claude.ai/artifact/9syBgHcHDGSGBMxEHp83Mi . Its last section "Gemini experiments and the simpler structure
    (25 Nov, R77 to R81)" holds today's tables, the proposed pipeline, and (added 13:30) the multi-act bottleneck and R83. Still to add there:
    rewrite check result, end-to-end F1 when measured.
  - Research update 25 Nov (R72 to R75): https://claude.ai/artifact/BhnZcYwpiLNJfSfrKVEJzS
  - Final report from 21 Nov (older): https://claude.ai/artifact/DnDaXshNr1g7W2cbWnF6au
- Data copied out of the old session scratchpad: `research_notes/handoff-data/`
  - `dev-single.jsonl` (190 single-turn dev items), `val-single.jsonl` (65 single-turn val items): ITEMS files for score runs.
  - `norerank.py`: search-only gold@k for openai / gemini (001) / gemini2 arms; writes `nr-<arm>.jsonl` next to itself.
    Run from the repo root with `PYTHONPATH=$PWD OPENAI_API_KEY=sk-invalid .venv/bin/python research_notes/handoff-data/norerank.py gemini2`,
    then `... norerank.py report`.
  - `nr-openai.jsonl`, `nr-gemini.jsonl`, `nr-gemini2.jsonl`: saved search-only rankings (dev+val).
- Database: `chunks.embedding_gemini` (gemini-embedding-001) and `chunks.embedding_gemini2` (gemini-embedding-2), both 1536 dims,
  all 17,207 rows, HNSW indexes. The app still uses `embedding_large_v2` (OpenAI).
- Query vector cache: `eval/.query-vectors.json` (OpenAI, Gemini 001 and Gemini 2 vectors for dev and val last turns).

## 3. Results so far (all measured)
Journey (owner's numbers): 3-small 0.29, 3-large 0.47, top_k 8 to 12 over 0.53, gpt-4.1 + gap search + Decide 0.637 test / about 0.70 val.

| Round | What | Result | Verdict |
|---|---|---|---|
| R77 | gemini-embedding-001 | search only @12 0.727 vs OpenAI 0.574; with cross-encoder +0.014 (ns) | superseded by R80 |
| R78 | gemini-3.8-flash answer, app prompts, val 65 fixed 12 | F1 0.627 vs gpt-4.1 0.714 | dropped (over-cautious) |
| R79 | flash with own prompts (`eval/gemini_prompts.py`) | val F1 0.737 vs gpt-4.1 0.714 (+0.023, CI -0.036 to +0.083); dev status +0.068 | equal to gpt-4.1, owner chose flash |
| R80 | gemini-embedding-2 | search only @12 0.763 (OpenAI 0.574, 001 0.727, today's OpenAI+cross-encoder 0.726); cross-encoder on top adds -0.004 | best retriever |
| R81 | gpt-4.1-mini LLM reranker | no measurable gain (-0.011 and +0.019, both CI cross 0) | drop it |
| R83 | act-diversity quota on embedding-2 | dev best +0.009 (ns), val -0.018 | dropped |

Bottleneck (val, tuned flash, 52 answerable): search shows 75.5% of gold; flash cites 90.6% of shown gold; 13.2% of citations non-gold.
Search loses about 2.5x more than the answer step. Multi-act questions: gold@12 0.597 vs 0.833 single-act; the missing piece is
usually a whole second act that is not in the ranked list at all.

One number for the mentor: Flash F1 0.737 on val (gpt-4.1 0.714, same context). No end-to-end Gemini F1 yet.

Google spend 25 Nov: about $5.50 (001 embeddings $0.90, R78 $0.41, R79 dev about $2.55, R79 val $0.44, embedding-2 about $1.20).
OpenAI: $0.0003.

## 4. How to run (no OpenAI spend)
```
export OPENAI_API_KEY=sk-invalid ANSWER_MODEL=gemini-3.8-flash \
  ANSWER_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/ ANSWER_API_KEY_ENV=GEMINI_API_KEY
# answer step with fixed context (BASE gives each question its 12 пункты); resumes from OUT
.venv/bin/python -m eval.gemini_prompts run OUT.jsonl research_notes/handoff-data/dev-single.jsonl eval/score-dev-decide-strict-mini.jsonl tuned
.venv/bin/python -m eval.gemini_prompts run OUT.jsonl research_notes/handoff-data/val-single.jsonl eval/score-val-fixed12-decide-41.jsonl tuned
# flash rewrite check (R82, not run yet)
.venv/bin/python -m eval.gemini_prompts rewrite eval/score-dev-decide-strict-mini.jsonl OUT.jsonl
# embedding-2 tools: add GEMINI_EMBED=2 (without it, gemini-embedding-001)
GEMINI_EMBED=2 .venv/bin/python -m eval.gemini_embed queries|rank|report [val]
```
- Use `eval/score-dev-decide-strict-mini.jsonl` as dev BASE: `score-dev-k12` misses today's rewrite cache and falls back to paid search.
- Google errors: 402 = billing out (owner tops up); 503 "high demand" = Google overload, wait and retry.
- gemini-embedding-2 ignores `taskType`; the task is put in the text ("task: search result | query: ...", "title: none | text: ...").

## 5. Next steps (in order)
1. R82 flash rewrite check. Blocked since 12:20 on 25 Nov by Google 503 for gemini-3.8-flash; owner said retry later ("try flash again").
   Measure: does flash fire clarification wrongly (gpt-4.1-mini never asks back at rewrite on dev), and on the 27 multi-turn (type H)
   items, gold@12 of the flash rewrite vs the saved gpt-4.1-mini rewrite, both searched with embedding-2. Tune a flash rewrite prompt
   in `eval/gemini_prompts.py` only if it fails.
2. Question splitting for multi-act (owner must say "go split"; small paid test, under $1 Google): flash breaks a multi-act question
   into parts, one embedding-2 search per part, merge into top 12. Measure gold@12 on dev multi-act vs embedding-2 alone; confirm on val.
3. End-to-end all-Gemini dev run (approved, up to $3 Google, no OpenAI): embedding-2 hybrid search, top 12, no cross-encoder, no LLM
   reranker, flash rewrite + Decide + answer with tuned prompts. Needs: app support for Gemini query embeddings (today the app embeds
   queries with OpenAI only), built as a switch per AGENTS.md (max 3 open switches, R-number, keep rule set before the run).
   Compare F1 vs today's pipeline on dev, then val.
4. Then: cross-act links (chunk_links / repeal data) to pull in a referred act; precision of the 13% non-gold citations.
5. gemini-4-carbon: later, not now (owner). Price $2/$10 per 1M until 30 Nov, then doubles.
6. Update the architecture decision report (link above) with each result. If the Gemini answer track is ever dropped, delete the R78 switch.
7. Ask the owner to rotate the Gemini key (it was printed once in a local tool output earlier).
