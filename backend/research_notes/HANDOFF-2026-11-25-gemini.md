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
- Committed and pushed on `exp/gemini` (c4a0360, 25 Nov 13:30): embedding-2 switch, rewrite check, gemini2 ranks, R79 to R83 notes, this file, handoff-data.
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
1. R82: closed, not needed (owner 25 Nov: keep gpt-4.1-mini for rewrite). R84 (hybrid weights retuned for embedding-2): dropped, today's 1:3 k60 already fits; val untouched. Owner wants search accuracy raised offline before any paid end-to-end run, and val used once per round, only for a dev winner.
   R85 additive split on embedding-2: dropped (multi-act does not move). R86 diagnosis: on the rewrite, 39 of 40 missing gold acts ARE in the list (21 at rank 13 to 30); Customs Code is 11 of 40; act titles cannot find them (median rank 31, 115 titles Uzbek); cross-act links reach at most ~15% (R70). Remaining multi-act lever: answer step reads more than 12 (paid flash run).
   26 Nov, all free, all dropped: R84 on rewrites, R85, R86 diagnosis, R88 BM25 rerun, R89 quota/links/neighbours on embedding-2, R91 Uzbek titles (no problem) and code slot (swap +0.010, CI touches 0). R90: four papers read in full text; owner decided no embedding fine-tuning. Owner chose: try 15 пункты (flash Decide screen, eval/read20_screen.py switched to 15, about $0.80) when Google flash stops returning 503. G: known limit now; later a trained ask-back classifier (LoRA, about 3k synthetic Russian examples with hard negatives) on the owner's new Modal account (profile g-project, set up by the owner with modal token new; never paste tokens in chat). Architecture doc https://claude.ai/artifact/9syBgHcHDGSGBMxEHp83Mi is not reachable from a Claude Code chat; update it from the doc's own Start chat.
   F (not found) already 23/23 dev, 10/10 val with tuned flash. G (ask back) 11/18 dev: one-shot invented-example Decide prompt test agreed with owner, owner worried about overfitting; keep rule must weigh over-asking on answerable.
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

- 26 Nov, owner decision: no LLM judge now (paid). Possible later as a second, report-only score on final runs (different model family, checked against about 30 to 50 owner-scored answers, Spearman at least 0.7, as in the Metric AI Lab paper); citation F1 stays the deciding score.

## 26 Nov, end of R104
- R104 done (see RAG_RESEARCH): HyDE end to end on dev, overall +0.015 noise, multi-act +0.051 real. Val run is next, needs owner OK (~$0.5).
- Mentor Google Doc got section 11 (pasted 26 Nov, nothing earlier changed). Word research notes updated: ~/Downloads/Customs RAG architecture decision report (26 Nov).docx.
- Owner will restrict the Google Doc link (it was anyone-can-edit).
- All R84 to R104 work still uncommitted on exp/gemini.
- R105: Ragas installed (uv, ragas 0.4.4), eval/ragas_check.py agrees with eval.score (0 mismatches). Explainer artifact: https://claude.ai/artifact/UW9tEqrxgYVngq8WWJJ6iQ (s3-a04 traced). Word notes got the same chapter. Golden CSVs in reports/golden-csv/ (dev, val; test not exported).
- Next free checks: keyword side filtering (OR query matches 93% of rows), short chunk paths (needs re-embed), then HyDE into app.

## 26 Nov, book update change list (next session)
Book: https://claude.ai/artifact/FmQQgMqHTQKPCZywwBQo5T . Companion (current, read first): https://claude.ai/artifact/UW9tEqrxgYVngq8WWJJ6iQ .
Read the whole book first, then update chapter by chapter:
- Hero, 02 Embeddings, 03 Index: text-embedding-3-large to gemini-embedding-2; redo numbers on the new column.
- 04 Rewrite: add HyDE right after it (R98, R103, R104).
- 05 Keyword: add the measured problem: OR query matches 16,029 of 17,207 rows (93%).
- 06 Hybrid + RRF: remove "wide pool 250 + 5 acts"; add the s3-a04 rank-13 example.
- 07 Cross-encoder, 08 LLM reranker: mark "measured, then dropped in the Gemini plan", with why (R80, R81).
- 09 Generation, 10 Graph: add Decide (Flash).
- 12 Evaluation: Ragas section outdated; we ran its ID metrics (R105, 0 mismatches); add scoring-code-check note.
- 13 Losses, 14 Experiments: new numbers (124 / 43 / 119 fate, R84 to R105).
- 15 Serving: Flash, cost per question.
- New: s3-a04 end-to-end trace, gold set risk, other metrics.
Numbers for the book (checked against RAG_RESEARCH R90 to R105, 26 Nov):
- Search: embedding-2 alone gold@12 0.763 (R80); HyDE mix dev 0.794 to 0.823 (+0.029, R98), val 0.714 to 0.756 (+0.042). Flash writes HyDE; mini is second best (+0.015, R103).
- End to end dev 217 (R104): today 0.685, HyDE 0.701 (+0.015 ns); multi-act 0.516 to 0.567 (+0.051 real). Cost $0.0062 to $0.0068 per question.
- Multi-act gold fate (286), today then HyDE: cited 119 to 130, shown not cited 43 to 50, never shown 124 to 106.
- s3-a04: base law st-7 vector rank 11, fused rank 13 (RRF 0.04225 vs 0.04286 at 12); with HyDE shown at 10.
- Keyword side: OR query matches 16,029 of 17,207 chunks (R105). Ragas ID metrics equal eval.score F1 on every item (0 mismatches).
- Dropped on embedding-2, for the Experiments chapter: R84 to R86, R88, R89, R91 code slot, R92 15 пункты (3 gold lost), R93 old gap queries, R94, R95 sibling merge, R96 section nodes (worse), R97 act graph, R99 fresh gap judge (best gap result, CI touches 0), R100 score fusion, R102 annex names (small +, fold into re-ingest).
- Open: R104 val run (~$0.5, owner OK needed); contextual retrieval / doc2query cost $3.4 to $21 (R101, owner decision).
- 26 Nov mentor advice (8 points) checked: reranker retest already done (R80); literal not-found check close to R63. R106 separate HyDE search with RRF: dropped, mix stays (mix does not hurt single-act search). Next free: 0.45 gate check on embedding-2, lemma not-found check, then Decide exclude mode (small flash cost).
- R107: 0.45 gate never fires on embedding-2 (all dev >= 0.69; not_found overlaps answerable). Remove it in the Gemini switch. Next free: lemma not-found check.
- R108: literal not-found check dropped (flash answers 0 F items on dev; stems gate would hold 63/150 right answers). Next: Decide exclude mode on fixed context (small flash cost, needs owner OK).
- R109 Decide exclude mode finished 217 of 217: gold picked 283 to 293, +0.046 per item (CI +0.00003 to +0.092); non-gold +0.36 per item (limit +0.5); wrong statuses 31 to 27. Screen passes narrowly. Next: one end-to-end dev exclude arm vs saved R104 arm B, about $1.34 Google, owner approval needed.
- R110 (27 Nov, $0): `eval/gold_audit.py` created stage trace `reports/bottleneck-stage-diagnostic-2026-11-27.csv` and blinded expert packet `reports/golden-audit-packet-2026-11-27.csv` (15 dev, 15 val). R104 HyDE dev: 125 gold not shown, 55 shown not selected, 22 selected not cited; multi-act 106 / 33 / 17 versus single-act 19 / 22 / 5. The packet hides gold/status/reference/model answer. Do not edit gold until a human records decisions before results are viewed.
- R111 (27 Nov, $0): owner explicitly approved label-only test access. Full system audit at `reports/Full RAG system audit 2026-11-27.md`; detailed notes `research_notes/Full RAG system audit/`. All 400 rows structurally pass; 398/400 reconstruct from stored raw/judge/review. Review queue: one repealed source, 70 unknown-status items, 7 authority handoffs, 2 inferred boundaries, provenance repair for test:s4-c11 and test:s4-c12. All three golden roles were Claude sub-agents, no human attorney review. No test system run, score, tuning, or prompt use occurred.
- R112 (27 Nov, $0): primary-source gold-risk research. Keep repeal F item, six handoffs, and two inferred boundaries; propose only dev:s2-a17 add lex-5131865/pril-1/p-2 (separate approval needed). Normalize 38 documents unknown to in_force as metadata only (separate approval). Quarantine test:s4-c11 and test:s4-c12 from provenance-sensitive claims, no test edit. Next free: build rank-13-to-30 exchange-frontier diagnostic (new eval function needs owner approval); next paid: Decide exclude end-to-end ($1.34, owner approval).
- R113 (27 Nov, $0): exchange-frontier oracle passes headroom screen on 74 multi-act dev items: 11 eligible rank-13-to-30 absent-act companions; gold recall +0.028 (CI +0.009 to +0.047), complete-act coverage +0.054 (CI +0.021 to +0.087), halves +0.064 / +0.044. It is label-aware only, not deployable. Next needs owner approval: label-free policy simulator before any end-to-end allocation arm.
- R114 (27 Nov, $0): label-free absent-act exchange policy dropped. 68 exchanges, 6 shown-gold evictions, gold recall -0.007 (CI -0.031 to +0.017), complete-act coverage +0.014 (CI -0.021 to +0.048), one half negative. No allocation arm. Remaining system action is Decide exclude end-to-end, about $1.34 Google, explicit owner approval required.
- R115 (27 Nov, approved Google run): Decide exclude end-to-end dropped. F1 0.701 to 0.705, +0.004 (CI -0.017 to +0.026); selected gold +0.022 real but cited gold +0.010 noise; precision -0.005, non-gold citations +0.088/item, multi-act F1 -0.009. No val run. Deleted exclude prompt/screen/runner flag; output remains `eval/score-dev-e2-hyde-exclude-flash.jsonl`.
- R116 (27 Nov, approved Google val confirmation): HyDE end-to-end dropped. Same 69 val items, saved rewrites, tuned Flash Decide and answer; only fixed normal versus HyDE-mix retrieval context changed. Overall F1 0.670 to 0.662, -0.009 (CI -0.038 to +0.021); status unchanged 0.841, precision +0.001, recall -0.007. Multi-act n=26 F1 0.496 to 0.515, +0.019 (CI -0.004 to +0.042), promising but inconclusive. Do not promote HyDE. Outputs: `eval/score-val-e2-flash.jsonl`, `eval/score-val-e2-hyde-flash.jsonl`.

## Next work order, frozen 27 Nov

Gemini experimentation is closed for now. R104 looked positive on dev but R116 did not confirm it on val; HyDE stays dropped. R109/R115 Decide exclude is also dropped. Do not add either to the running app.

The next branch is gold-truth and root-cause work, in this order:

1. **Corpus legal-status verification, free.** Re-check all 38 local `unknown` documents against their official Lex pages. Record Lex URL, visible positive status text (for example `Amalda`) or repeal text, and verification date. Do not silently convert `unknown` to `in_force`: update only with positive official evidence; otherwise retain `unknown`. This is metadata safety, not an F1 improvement.
2. **Free headroom check.** On the already scored 39-question NotebookLM comparison, compute deterministic per-question `max(our_F1, notebooklm_F1)`. It measures whether the systems solve complementary questions. Preserve the exact shared subset and scorer.
3. **Frozen LLM-judge audit preparation, no calls yet.** Add eval-only sampler/runner and immutable lock bundle: 30 group-aware dev calibration rows and 20 val confirmation rows. Strata: multi-act, F, G, F1 successes/failures, long or many-citation answers. Freeze question, rewrite, answer, status, sentence citations, shown/cited text, reference answer, run/model/prompt IDs, seed and SHA-256 hashes. One structured independent-model call must return citation entailment, answer faithfulness, completeness, and reference alignment. Test remains untouched. Run dry mode and obtain the exact cost before asking for paid approval. LLM scores are exploratory diagnostics; deterministic citation F1 remains primary.
4. **Blind NotebookLM gold audit, dev and val only.** Start with high-risk items: F/G, multi-act, unknown-status linked, NotebookLM disagreements, plus a stratified control sample. Do not show gold answer/status/citations. Treat disagreements as candidates only; verify any proposed correction against official source text and store separately as v1.1 candidates. Do not modify v1.0 automatically or use test.
5. **Oracle answer-step diagnosis, dev only, paid after a cost estimate and approval.** Give the current answer path gold provisions plus distractors, 12 total. High oracle F1 means retrieval/context allocation remains the bottleneck; low oracle F1 means generation, Decide, citation granularity, alternatives or gold quality is the main constraint.

For any paper: call the gold set "LLM-generated and automatically audited", not expert-validated. ChatGPT and NotebookLM are cross-model automated review only. No human ceiling may be claimed without independent human/legal-expert assessment.
