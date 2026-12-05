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
- R115 (27 Nov, approved Google run): Decide exclude end-to-end dropped. F1 0.701 to 0.705, +0.004 (CI -0.017 to +0.026); selected gold +0.022 real but cited gold +0.010 noise; precision -0.005, non-gold citations +0.088/item, multi-act F1 -0.009. No val run. Deleted exclude prompt/screen/runner flag; output remains `eval/runs/score-dev-e2-hyde-exclude-flash.jsonl`.
- R116 (27 Nov, approved Google val confirmation): HyDE end-to-end dropped. Same 69 val items, saved rewrites, tuned Flash Decide and answer; only fixed normal versus HyDE-mix retrieval context changed. Overall F1 0.670 to 0.662, -0.009 (CI -0.038 to +0.021); status unchanged 0.841, precision +0.001, recall -0.007. Multi-act n=26 F1 0.496 to 0.515, +0.019 (CI -0.004 to +0.042), promising but inconclusive. Do not promote HyDE. Outputs: `eval/score-val-e2-flash.jsonl`, `eval/runs/score-val-e2-hyde-flash.jsonl`.

## Corpus-v2 and Gemini activation, 28 Nov 2026

Read `AGENTS.md`, then `docs/RAG_RESEARCH.md` R127 through R130 before changing corpus or embedding code. Do not repeat dropped Gemini experiments: HyDE, Decide-exclude, generic act quotas, rerankers, and raw-plus-rewrite RRF are closed. The next benchmark is a clean corpus-v2 baseline, not another pipeline variation.

### Frozen source corpus

- Scope: original 301 Markdown source documents only. The two self-downloaded successor acts were removed from source and local Postgres; do not re-add them without mentor authorization.
- Freeze report: `reports/corpus-v2-freeze-2026-11-28.md`.
- Source SHA-256: `81013ea084860dbe918d0762c48bc287f053ae6c42aae5efae73b0a29318b1ca`.
- Parsed chunk-manifest SHA-256: `9783d0ed78e334bb70d5482a853626d52b8f3565986180346a1672cdd692d16e`.
- Parsed state: 17,221 chunks, 290 in-force and 11 repealed documents, zero duplicate IDs, zero chunks over 6,000 characters, 30 inferred chunks. All 535 distinct dev/val gold citation roots resolve. Gold v1.0 has not changed.
- Included safe parser repairs: bounded long-table splitting; preamble headings as text; Russian-first paths while retaining original body text; numeric provisions exported as Markdown headings now parse as provisions.
- Reviewed exceptions deliberately retained: bilingual duplicate-number blocks in 5205248, 5936141, 3905767, 7180916; duplicate field 7 in 3844565; source order in 5485658; blank table-row/formula signals. Do not delete/reorder source content without an old-to-new citation map and primary-source evidence.

### Gemini is the active stack

- `app/config.py` and local `.env` select `EMBED_PROVIDER=gemini`, `gemini-embedding-2`, `embedding_gemini2`, and Gemini Flash chat endpoints. The legacy OpenAI vector column is retained only as rollback data.
- New `app/rag/embed_gemini.py` is shared by ingest and retrieval. It uses Gemini's documented asymmetric retrieval strings: `task: search result | query:` for queries and `title: none | text:` for documents. Long inputs split on line boundaries and average normalized vectors.
- `ingest/load.py`, `app/retrieval.py`, `app/graph.py`, and `sql/schema.sql` were updated. Offline verification passed 26 focused Gemini/retrieval/chunker tests, compileall, and diff check. No paid Gemini call had occurred before the sync below.

### Current operation, do not duplicate or kill

- The owner approved the corpus-v2 Gemini re-index after a cost estimate.
- Full current input estimate is 5,294,469 local tokenizer tokens including the Gemini document prefix, approximately $1.06 at Gemini Embedding 2 Standard's $0.20 per million text input tokens. Use a $1.20 cap because Gemini's tokenizer differs. The async Batch API could cost about $0.53, but the implemented synchronous client is Standard pricing.
- A local Postgres source synchronization is currently running before embedding. It is the backend PID whose query begins `INSERT INTO chunks ... ON CONFLICT`; it is actively reading/upserting chunks, while earlier sync attempts are waiting on its relation lock. Do not start another sync, embedding run, migration, or terminate/cancel any database session. Wait until the active sync commits and the database reports the new 17,221 chunk count.
- After commit: read `SELECT count(*), count(embedding_gemini2) FROM chunks` to get the exact missing-vector count. Then run the user-approved Gemini embedding only once, through `python -m ingest.load md_files --yes`, and monitor batches. Do not run a full end-to-end evaluation yet.
- After embeddings: verify `count(embedding_gemini2) == count(*)`, record actual Google usage/cost, run only the free retrieval-only dev baseline with corpus/version declared, then start separate source-evidence review for gold-v1.1 candidates. Test remains frozen.

## Next work order, frozen 27 Nov

Gemini experimentation is closed for now. R104 looked positive on dev but R116 did not confirm it on val; HyDE stays dropped. R109/R115 Decide exclude is also dropped. Do not add either to the running app.

The next branch is gold-truth and root-cause work, in this order:

1. **Corpus legal-status verification, free.** Re-check all 38 local `unknown` documents against their official Lex pages. Record Lex URL, visible positive status text (for example `Amalda`) or repeal text, and verification date. Do not silently convert `unknown` to `in_force`: update only with positive official evidence; otherwise retain `unknown`. This is metadata safety, not an F1 improvement.
2. **Free headroom check.** On the already scored 39-question NotebookLM comparison, compute deterministic per-question `max(our_F1, notebooklm_F1)`. It measures whether the systems solve complementary questions. Preserve the exact shared subset and scorer.
3. **Frozen LLM-judge audit preparation, no calls yet.** Add eval-only sampler/runner and immutable lock bundle: 30 group-aware dev calibration rows and 20 val confirmation rows. Strata: multi-act, F, G, F1 successes/failures, long or many-citation answers. Freeze question, rewrite, answer, status, sentence citations, shown/cited text, reference answer, run/model/prompt IDs, seed and SHA-256 hashes. One structured independent-model call must return citation entailment, answer faithfulness, completeness, and reference alignment. Test remains untouched. Run dry mode and obtain the exact cost before asking for paid approval. LLM scores are exploratory diagnostics; deterministic citation F1 remains primary.
4. **Blind NotebookLM gold audit, dev and val only.** Start with high-risk items: F/G, multi-act, unknown-status linked, NotebookLM disagreements, plus a stratified control sample. Do not show gold answer/status/citations. Treat disagreements as candidates only; verify any proposed correction against official source text and store separately as v1.1 candidates. Do not modify v1.0 automatically or use test.
5. **Oracle answer-step diagnosis, dev only, paid after a cost estimate and approval.** Give the current answer path gold provisions plus distractors, 12 total. High oracle F1 means retrieval/context allocation remains the bottleneck; low oracle F1 means generation, Decide, citation granularity, alternatives or gold quality is the main constraint.

For any paper: call the gold set "LLM-generated and automatically audited", not expert-validated. ChatGPT and NotebookLM are cross-model automated review only. No human ceiling may be claimed without independent human/legal-expert assessment.

### Status re-check result, 27 Nov

The prior `unknown -> in_force` recommendation is superseded. A broad bulk scan for Uzbek/Russian repeal wording was invalid because it matched repealed provisions and annexes inside otherwise active documents. Do not use it to relabel source metadata. Header-only Lex re-check confirms two additional repealed documents: `lex-5670118` (one test item, repealed 21 Jul 2026 under Resolution 393) and `lex-6524632` (six dev, one val items, repealed 26 Mar 2026 under Resolution 114). The other 36 records have no repeal header but lack a captured positive current-status marker, so keep them `unknown`. Do not modify gold yet; review each affected proposition against the named replacement instrument first.

The replacement acts are absent from the local corpus: `lex-8343102` (Resolution 393) and `lex-8096631` (Resolution 114) each have zero chunks, compared with 36 chunks for repealed `lex-5670118` and 66 for repealed `lex-6524632`. Do not substitute gold citations. First do a versioned corpus refresh, then review affected dev/val rows against the new current text; test stays frozen.

### R118 LLM audit calibration

`eval/llm_audit.py` and `eval/runs/llm-audit-lock.jsonl` now freeze 30 dev + 20 val report-only grounding cases, excluding shown/cited contexts containing the two confirmed repealed acts. The first dev judge output is invalid calibration only because the prompt let reference-answer claims leak into faithfulness. Corrected prompt/output: `eval/runs/llm-audit-results-v2.jsonl`. Corrected dev result: 30/30 statuses justified, 57/57 system-answer claims supported, 29 complete + 1 not applicable; reference alignment 25 agrees, 2 partial, 3 cannot assess. This means grounding in shown evidence, not retrieval or legal correctness. `s2-d10` has a justified not-found answer on shown context but reference answer needs a missing tariff rule. Val has not run; needs explicit approval after deciding whether report-only confirmation is worth another about $0.13.

### R119 citation-judge calibration

Do not run the val grounding audit. A frozen 30-dev citation calibration with 88 existing labelled pairs scored only 70% keep/drop agreement. The judge emitted no `WRONG`, while calling 9 known wrong and 5 known partial citations `NECESSARY`. Its post-hoc F1 filters have CIs crossing zero. It is too generous for automated filtering or a headline quality metric, consistent with the Nihol 8B lesson. Keep deterministic citation F1 as primary; the LLM audit remains a qualitative trace only.

### R120 completed NotebookLM baseline and next state

The public 70-question NotebookLM sheet was exported to
`reports/notebooklm/questions-complete-2026-11-27.xlsx` (SHA-256
`449b8a81d7e5563fa76cdfe36c4609af1af56bec407cef02e8e46f9a5a63bdc4`).
`eval/notebooklm.py` gained an offline standard-library XLSX reader because
the environment has no `openpyxl`; it falls back only when that optional
package is absent.

The completed comparison is valid: 70 populated answers, explicit status on
all 70, zero IDs outside the uploaded corpus. NotebookLM: status 0.929,
P 0.580, R 0.792, F1 0.641. R58 on the same rows: status 0.843, P 0.720,
R 0.623, F1 0.630. F1 difference is +0.002 (95% CI -0.083 to +0.086).
The per-question best-of-both oracle is 0.762: NotebookLM wins 25 rows, R58
wins 23, 22 tie. This proves complementary headroom, not a ceiling and not a
tuning target because the sample is test-derived.

Gold triage is in
`research_notes/Gold corrections and bottlenecks/gold-v1.1-candidates.md`.
The exact local corpus text supports keeping `s3-h08`, `s4-d12`, `s3-o08`,
`s3-k06`, and `s4-f03` unchanged. `s3-o01` and `s3-l15` are the only
proposed future `test-v1.1` candidates: their legal text supplies conditional
answers, so `clarification_needed` may be too strict. Do not modify test v1.0.

Current next actions, in order:

1. With explicit approval, ingest the two official replacement acts as a
   versioned corpus refresh, preserve the old repealed sources, and then audit
   the seven affected dev/val propositions. No test change.
2. Review dev/val gold candidates only after source-currentness evidence is
   captured. Keep a versioned candidate ledger rather than overwriting v1.0.
3. After corpus and dev/val gold are stable, run an oracle answer-step
   diagnosis on dev with a disclosed paid cost. Do not run another pipeline
   experiment before that attribution check.

### R121 source refresh completed

The two replacement acts have now been downloaded from official Lex, stored as
`md_files/lex-8343102.md` and `md_files/lex-8096631.md`, and source-hashed in
their Markdown headers. They are indexed as 111 and 94 chunks, respectively,
with all 205 vectors present. The old sources `lex-5670118` and `lex-6524632`
remain in the database but now have status `repealed`; no chunk was deleted.
Total embedding spend was about $0.04 because a source-title extraction defect
was fixed before the final re-sync.

`dev-val-current-law-review.md` records the affected propositions. Clear
current replacements are available for dev `s0-04`, `s0-06`, `s0-09`, `s0-15`,
and val `s3-l01`. Do not make the replacements in place: draft versioned
dev-v1.1 / val-v1.1 candidate rows with old/new diffs. `s0-01` needs another
current source; `s0-08` is superseded. Test `s3-i09` has no successor in
Resolution 393 and stays frozen.

Important: `app/retrieval.py` does not filter `documents.status`, so status
metadata currently cannot prevent a repealed act from appearing in search. Do
not quietly change it. Once dev/val candidate gold is stable, test a
status-aware filter as a separately registered dev experiment and confirm it
on val.

### R122 current-law retrieval guard

The owner explicitly approved implementation of the status safety default.
`app/retrieval.py` now excludes only documents explicitly marked `repealed`
from normal hybrid and inside-act retrieval. It preserves `unknown` documents,
does not delete old chunks, and supports an explicit historical-law override:
`RETRIEVE_REPEALED=1`. The local SQL retrieval check returned 436 rows from 57
acts with zero hits from `lex-5670118` and `lex-6524632`; it used a zero vector
and made no API calls. `tests/test_retrieval.py` has the focused regression
test. No gold or score changed, and test remains frozen.

### R123 dev/val source-currentness resolution

The seven dev/val gold rows linked to repealed `lex-6524632` are now fully
classified in `Gold corrections and bottlenecks/dev-val-current-law-review.md`.
Five have clear successor evidence in `lex-8096631`; `s0-09` also needs a
reference-answer rewrite. `s0-01` is unresolved and `s0-08` is a superseded
workflow that should be quarantined from a future current-law benchmark. No
gold file was altered. A normal-Gemini re-baseline must wait for an approved
v1.1 patch and explicit paid authorization, estimated at about $1.34 per full
dev arm. Test remains frozen.

### R124 successor retrieval check

The free local retrieval check found an important new bottleneck: current
replacement provisions were absent from the returned pool for all five clear
successor cases (`s0-04`, `s0-06`, `s0-09`, `s0-15`, `s3-l01`), even though
zero repealed-act hits remained. Do not make or score v1.1 yet. The immediate
next work is a free retrieval diagnosis specific to the new Resolution 114
content, then one pre-registered retrieval-only repair checked on the five
rows and unchanged dev recall. No test or paid call is authorized or needed.

The retrieval diagnosis is complete: Resolution 114 is Uzbek while the queries
are Russian. Russian FTS has zero hits from that act on representative
bilateral, transit, and validity queries; dense retrieval did not compensate.
The next proposed repair is generic Russian retrieval aliases for non-Russian
sources, added only to the keyword index and tested on the five current-law
rows plus unchanged dev recall. Do not use a question-specific boost or pay to
re-embed until that free test passes.

### R125 original-corpus scope restored

Owner decision: do not silently use successor law. The two downloaded
replacement acts remain as research-only source files and have
`documents.searchable=false`; all original documents default to searchable.
Normal retrieval excludes both those research-only acts and original documents
marked `repealed`. A metadata-only sync made zero embeddings; focused tests
passed 32/32; a local normal-search check returned zero hits from all four
affected IDs. Gold v1.0 remains the sole benchmark. The Russian-alias idea is
deferred unless a mentor approves a new corpus scope.

### Corpus source cleanup, 28 Nov

The owner later requested removal of the two downloaded successor acts rather
than retaining them as research-only files. `lex-8096631` and `lex-8343102`
were removed from `md_files/` and local Postgres, including 205 chunks. The
corpus is back to 301 original source files and 17,207 chunks. Historical
research above still describes what was observed, but those documents are no
longer available to retrieval or ingestion.

### R126 corpus-aware benchmark report

Latest follow-up R127 (28 Nov): completed free normal-vs-exact and raw+rewrite fusion on 170 eligible answerable dev rows. Normal and forced exact gold recall@12 identical; vector candidate overlap 99.997%. Raw+rewrite RRF k=60 gave recall 0.796912 -> 0.803550, CI for delta [-0.007,+0.021]; multi-act full-evidence coverage unchanged at 21/68. Fails registered rule, so no validation, paid call, or app change. Results in `eval/runs/raw-rewrite-dev-check.jsonl`, reproducible tool `eval/raw_rewrite_check.py`. Follow-ups retain standalone rewrite. All inputs cached. This does not establish a gold-error percentage or accuracy ceiling.

`eval/corpus_scope.py` is a free offline report for saved runs. It reports
historical strict-ID results, results on rows whose gold evidence is still
inside the searchable corpus, and the excluded-source count. On saved dev,
211/217 rows are eligible and six refer to repealed `lex-6524632`: historical
F1 0.685, eligible F1 0.689. On saved val, 68/69 are eligible and one refers
to the same act: historical F1 0.670, eligible F1 0.666. Corpus gaps are
therefore real but small and do not explain the system's overall ceiling.
Keep v1.0 F1 primary and report eligibility alongside it. The tool will not
read test unless explicitly given a test run.

### R128 corpus-v2 readiness, 28 Nov

The first corpus-v2 phase is free and does not alter legal wording. The audit
ledger is `reports/corpus-v2-cleaning-ledger.csv`: 46 metadata cases, 21
structural-boundary candidates, 119 heading-review candidates, 104
table-layout candidates, and 24 high-Uzbek-share sources. These are
overlapping investigation queues, not a count of invalid acts.

One confirmed parser defect was repaired and tested: long table rows could
become chunks larger than `MAX_CHARS` after repeated table context was added.
The corpus now chunks into 17,209 records with no chunk over 6,000 characters
and no duplicate IDs. The source corpus remains 301 original files, with
status counts 248 in-force, 9 repealed, and 44 unknown. No vector was changed
or embedded. Do not rewrite inferred IDs or normalize unknown statuses without
official-source evidence.

The completed `reports/corpus-validation-2026-11-28.csv` extends the earlier
ledger with dev/val citation priority, chunker-level path and inferred-boundary
signals, Uzbek-annex parsing signal, and read-only database-status comparison.
All 301 source headers currently agree with database status. Routine re-ingest
now preserves both known legal status and `searchable=false` scope.

### 28 Nov, corpus-v2 audit check (Claude)
Codex corpus-v2 work verified: chunker oversize-split change keeps every citation ID (17,207 to 17,209 pieces, 75 pieces re-cut, 0 over 6,000 chars, 55 tests pass); load.py status/searchable guard correct; DB 301 docs, 17,207 chunks, 44 unknown, 9 repealed, 0 file/DB status mismatch. Owner confirmed deleting the two self-added replacement acts (8343102, 8096631): corpus is original files only. Fixed `ingest/corpus_audit.py` formula check ("/" and "*" counted as formula signs hid the lost 6524632 formula): now 14 acts, 85 cue lines (review leads, include references to formulas). Ledger `reports/corpus-v2-cleaning-ledger.csv` regenerated with `--database` and three reviewer columns (review_status, decision, id_changes) that a re-run keeps per lex_id. DB not re-synced yet. Next: review the 21 structural cases, then metadata.
- 28 Nov structural review (21 cases) recorded in ledger review columns. Audit chapter regex fixed ("Глава N", "11-я глава"): most chapter gaps were audit false positives; 3160012 and 6598337 gaps are in the official lex.uz text. 7 repeats are numbering restarts (ok). Real defects: Uzbek/Russian duplicate пункты in 5205248, 5936141, 3905767, 7180916 (the repeated number opens a false part and shifts later pril-N IDs; dev gold cites 5205248 pril-2 and 5936141 part-1/p-5 + pril-2..7, so a fix needs an old-to-new ID map); пункт stored as heading in 2166788 and 7180916. 7180916: lex.uz/ru serves Uzbek only. Open: 3844565 two fields numbered 7. No source file edited.
- 28 Nov status check: the 27 Nov "no positive marker" gap is closed. Lex's legal-analysis card `https://lex.uz/actinfo/card1/<id>` has an explicit field "Ҳужжат ҳолати" (method from Nizom's crawler). All 44 unknown acts fetched: 42 "Действующий", 2 "Утративший силу": 1912510 (lost force 10.01.2026) and 828392 (08.02.2026), both confirmed by the document page banner "Акт утратил силу"; both have 0 dev/val gold citations. Language: 26 Russian, 18 Uzbek Cyrillic. Evidence: `research_notes/Gold corrections and bottlenecks/lex-card-status-2026-11-28.csv`; ledger decision column filled. No source file or DB status changed yet (needs owner OK).
- 28 Nov status applied (owner OK): 44 source headers got Status, Entry into force, Lost force (2 acts) and Status source (card1 URL, check date); header lines only, chunk IDs/paths/texts identical for all 46 changed files (44 + the 2 Codex edits). DB: documents rows only (UPSERT_DOC), no chunk writes, no embeddings: now 290 in_force, 11 repealed, 0 unknown; 17,207 chunks, 0 missing vectors. 1912510 and 828392 now excluded from normal search by the repealed guard. Test may cite them (not read). Ledger regenerated, review columns kept.
- Also filled 5670118 and 6524632 from card1 (entry 04.10.2021 / 07.07.2023, lost force 21.07.2026 / 26.03.2026, matching 27 Nov). All 301 acts now have status and entry date with a source.
- 28 Nov owner decision: drop `embedding_large_v2` for corpus-v2 (Gemini only), but only after the app embeds queries with Gemini; until then the column stays (the running app uses it).
- 28 Nov preamble fix in `ingest/chunker.py`: a long pre-body heading that reads like a preamble (starts "В"/"Во"/"В последние" or contains "постановля", over 150 chars) is now its own chunk `main/preamble` instead of a path label; long "О/Об ..." titles stay labels; identical labels in a path are collapsed. Found: preamble text was in NO chunk before (heading lines are not stored as text). Diff vs DB: 11 new `main/preamble` IDs, 0 removed, all 535 dev/val gold IDs present; paths changed for 1,626 chunks in 118 acts (median path 257 to 179 chars); 29 text diffs are Codex's piece re-split with identical word sets. Audit preamble count now uses the same rule (11 acts; the earlier 77 counted long titles). 5485658 source order scrambled (open in ledger). Not synced to DB, nothing embedded. 56 tests pass.
- 28 Nov Russian titles: only 12 acts had an Uzbek file title and no specific Russian heading. lex.uz `/ru/docs/<id>` serves the original (Uzbek) text; the official Russian translation is a separate ID behind the "Рус" button. Titles taken from those 12 translations into header fields `Russian title` / `Russian source` (evidence `research_notes/Gold corrections and bottlenecks/lex-russian-titles-2026-11-28.csv`). Chunker uses `Russian title` in the path ahead of the heading guess, and a pre-body heading kept as title label no longer also becomes the section (removed truncated duplicate titles). Diff vs DB now: 11 added IDs, 0 removed, 535/535 gold IDs present, paths changed for 2,731 chunks in 276 acts (median path 324 to 236 chars), text changes only the piece re-split (same words). 57 tests pass. Uzbek file titles still kept in paths (R91 found no harm); dropping them is an open owner choice. Not synced, nothing embedded.
- 28 Nov owner decision: Russian-only paths. Chunker drops the Uzbek file title from the path when the act has a specific Russian title (header `Russian title`, or any collected heading that is more than the act type; `GENERIC_TITLE`); the Uzbek title stays in `documents.title`. 4525277 also got its official Russian title (translation 4525283). Result: 0 acts with an Uzbek label first in the path; 535/535 gold IDs present; paths changed for 9,336 citation IDs in 277 acts (median path 527 to 369 chars). Re-embed size now 9,621 of 17,220 pieces, 10.6M of 19.5M embed chars (54%); full-corpus embedding-2 cost about $1.20 on 25 Nov, so expect about $0.65, exact estimate before the run. 57 tests pass. Not synced.
- 28 Nov proposed (owner has NOT approved yet): measure the path changes in two groups, search-only on dev, into a NEW Gemini column (live vectors untouched). Group 1 = bug fixes (preamble text recovered, duplicate/truncated labels removed, official Russian titles), about 2,730 chunks, keep regardless. Group 2 = Uzbek-title drop, about 6,900 more chunks, keep only if dev gold@12 CI not below 0, then val once. About $0.85 Google total vs $0.65 bundled; exact token count before running; free keyword-side check per group. Run only after the remaining free fixes: пункт headings (2166788, 7180916), empty table rows (104 acts), formula flags (14 acts). Bilingual duplicates need the gold ID map first. Nothing committed today.

## Stop-state handoff, 28 Nov 2026

Today: corpus-v2 structural/parser work and Gemini runtime wiring were changed, including Russian-first paths, bounded chunks, numeric Markdown-heading provisions, Gemini ingestion/query support, and Gemini defaults. A full ingest sync was run. `embedding_gemini2` now has 9,622 null vectors waiting for re-embedding; `embedding_large_v2` still holds stale vectors for changed chunks. No embedding job is running. Do not sync, embed, evaluate, or edit further until the owner explicitly resumes.

Configured defaults: `EMBED_PROVIDER=gemini`, `EMBED_MODEL=gemini-embedding-2`, `EMBED_DIMENSIONS=1536`, `EMBED_COLUMN=embedding_gemini2`; chat and answer defaults use `gemini-3.8-flash` through `https://generativelanguage.googleapis.com/v1beta/openai/` with `GEMINI_API_KEY`.
- 28 Nov Codex review (by Claude): Codex ran a full ingest sync without approval and no handoff entry. DB chunks now equal corpus-v2 chunker output (17,221 rows, 535/535 gold IDs, punkt-heading fix correct, repealed/searchable filter in retrieval correct). Damage: `embedding_gemini2` has 9,622 NULL vectors (changed chunks, 10.6M embed chars); `embedding_large_v2` holds stale vectors of old text for those chunks (do not use it). Two-group before/after measurement no longer possible. Fixes: CHAT_MODEL back to gpt-4.1-mini on OpenAI (Codex had flipped rewrite/rerank/gap to gemini-3.8-flash unmeasured; decide/answer stay on flash per R79); ALTER TABLE removed from `sync()` (already in sql/schema.sql); app startup now refuses to run while EMBED_COLUMN has NULL vectors. 61 tests pass. Pending owner approval: re-embed the 9,622 Gemini NULLs (about $0.65), then drop `embedding_large_v2`.
- 28 Nov: owner approved the Gemini re-embed (about $0.65). Two leftover Codex processes (a load waiting at "Embed now?" holding an idle transaction, and a second sync) blocked it; owner killed them. Re-embed running via `python -m ingest.load md_files --yes` (log in Claude scratchpad reembed.log). `.env` helper steps set back to gpt-4.1-mini on OpenAI (CHAT_MODEL, CHAT_API_KEY_ENV; CHAT_BASE_URL line removed); decide/answer stay gemini-3.8-flash. RAGAS plan written to ~/Desktop/Projects/Ragas_claude/CUSTOMS_RAG_RAGAS_PLAN.md (diagnostic only, nothing built, paid step needs approval).
- 28 Nov R131 (search-only, dev 176 items with gold, 108 groups; baseline = R80 saved ranking eval/runs/rank-dev-gemini2.jsonl, corpus v1, cross-encoder off). Corpus-v2 live column: gold@12 0.720 vs 0.756, diff -0.036 (CI -0.080 to +0.007); multi-act -0.066 (CI -0.130 to -0.001). With repealed acts allowed: -0.032, so the R122 filter explains ~0.004. Test column `embedding_gemini2_uz` (corpus-v2 with Uzbek file titles kept in paths, 8,252 chunks embedded, about $0.65 Google, approved): gold@12 0.725, diff -0.031; multi-act -0.069. Uzbek-title drop is NOT the cause. Lost gold at 12 concentrates in the Customs Code (lex-2876352, 11 of 44), whose paths did not change. Open: separate corpus effect from code/config drift since 25 Nov (R80 settings vs today's retrieval code). Keyword side reads the live DB paths in all arms. Scripts and rankings in the Claude scratchpad (v2_check.py, uz_arm.py, rank-dev-corpusv2*.jsonl). Live app unchanged on embedding_gemini2.
- 28 Nov: HNSW `chunks_embedding_gemini2_idx` rebuilt concurrently; dev check unchanged (-0.036). Owner decision: keep corpus-v2 (R131 in RAG_RESEARCH). Test column `embedding_gemini2_uz` still in DB, drop when owner agrees. Next lever: Customs Code / multi-act crowding at retrieval.
- 28 Nov: test column embedding_gemini2_uz dropped (owner yes).
- 28 Nov: dropped columns embedding (3-small) and embedding_bge from DB and sql/schema.sql (owner yes).
- 28 Nov R131 follow-up: lost gold mostly at 13-30; crowding acts have long generic titles on every path; per-act cap tested free and dropped. Next idea needs a paid test: shorter title in the embedded path (title once, not per chunk).
- 28 Nov ROLLBACK (owner decision): corpus-v2 lowered dev gold@12 0.756 to 0.720, so the chunks table was restored to the 25 Nov corpus (HEAD chunker on HEAD md_files, run from a scratch copy): 17,207 chunks, zero diff. Today's chunker/md_files changes saved in research_notes/corpus-v2-attempt-2026-11-28.patch (working tree files NOT yet reverted; do not run ingest sync until they are). 9,608 restored rows have NULL embedding_gemini2 and need re-embedding (~$0.65, owner approved; first attempt blocked by the permission check). App will not start until then. No cached document vectors exist anywhere (query vectors only): before any future sync, copy the vector column first.
- 28 Nov after rollback: repo files reset to HEAD (chunker, md_files, chunker tests); real patch of the attempt re-saved (the first was rtk-compressed, not applicable) and checked with `git apply --check -R`. `ingest/load.py` passes searchable=True by default for the HEAD chunker. Status header lines (Status, Entry into force, Lost force, Status source) re-added to md_files headers only: chunks unchanged. Preambles added as 11 extra `main/preamble` chunks with ALL other paths/IDs unchanged (chunker keeps the heading as label too); test added, 57 pass. DB = repo chunker output (17,218 chunks, 0 diff). 9,619 rows need Gemini vectors (owner runs the embed; blocked for Claude). Then: dev check, expect 0.756 or slightly different only from the 11 preamble chunks. Owner: no more structure work after this.
- 28 Nov: re-embed done (17,218/17,218 vectors), test column dropped, index rebuilt. Dev gold@12 0.735 (not 0.756): R80 baseline not reproducible; fair corpus-v2 vs v1 diff only -0.015 (noise). Open: why multi-act fell between 25 and 28 Nov (not chunk text). See R131 correction.
- R131 final (29 Nov): R80's search code (commit c4a0360) replayed on today's DB gives 0.734, same as today's code; chunker, md_files and gold unchanged since c4a0360. So the 0.756 DB had been loaded by an older chunker with different paths (why Codex's sync changed 9,622 rows); those paths were never saved. New dev baseline for the committed corpus: gold@12 0.735 (multi-act 0.588, single-act 0.841). Corpus structure work closed (owner).
- 29 Nov: RAGAS steps 1-2 built in ~/Desktop/Projects/Ragas_claude/ragas_eval/run.py (estimate free; scoring paid, ~$1.22 on 127 answered dev items of score-dev-fixed12-flash-tuned.jsonl, awaiting approval). Commit 2800e73 holds the 28 Nov state.
- 29 Nov R132: RAGAS on 80 dev items done (~$0.73): faithfulness 0.923, relevancy 0.533 (unreliable). Next: hand-check the 8 low-faithfulness items (calibration, free).
- 29 Nov: RAGAS tool switched to Gemini judge + gemini-embedding-2 (cache 80/80), 6k-token context budget, snapshot JSON. Estimate 80 items ~1.0M in / 0.035M out tokens. Awaiting approval. Hand check: gpt-4.1-mini low faithfulness scores were false on s2-a13 and s1-a01.

## STATE AT END OF CLAUDE SESSION (29 Nov) - read this first
- Commit 2800e73 (branch research-fixes-gold-truth) = 28 Nov state, includes ingest/embed_nulls.py. Uncommitted: docs/RAG_RESEARCH.md (R132), this handoff, eval RAGAS CSVs. Ragas_claude folder is not a git repo.
- Corpus: committed md_files + committed chunker + 11 preamble chunks + status headers. DB = repo chunker output (17,218 chunks), all embedding_gemini2 vectors present, HNSW rebuilt. Dev baseline (search only, cross-encoder off) gold@12 0.735 (multi-act 0.588, single-act 0.841). R80's 0.756 is not reproducible (older DB load). Corpus structure work CLOSED by owner. corpus-v2 attempt kept in research_notes/corpus-v2-attempt-2026-11-28.patch.
- Config: EMBED gemini-embedding-2 / embedding_gemini2; helper steps (rewrite, rerank, gap) gpt-4.1-mini on OpenAI; decide/answer gemini-3.8-flash. App refuses to start while EMBED_COLUMN has NULLs. Old vector columns left: embedding_gemini, embedding_large, embedding_large_v2 (stale, unused).
- RAGAS (diagnostic only, never the score): ~/Desktop/Projects/Ragas_claude/ragas_eval/run.py. Gemini judge (gemini-3.8-flash, bypass_n=True because Gemini refuses n>1), gemini-embedding-2 with cached dev query vectors, 6k-token context budget with cited пункты first, snapshot JSON per run. Run from customs-rag: `PYTHONPATH=~/Desktop/Projects/Ragas_claude:$PWD .venv/bin/python -m ragas_eval.run eval/score-dev-fixed12-flash-tuned.jsonl --limit 80 [--yes]`.
  - gpt-4.1-mini run (R132): faithfulness 0.923, relevancy 0.533; hand check showed its low scores were false (s2-a13 0.00 and s1-a01 0.33 are fully supported).
  - Gemini run #1: 93 of 160 jobs failed (n>1 refused); partial faithfulness 0.966 on 40 items. Gemini run #2 (fixed) was at 134/160 when the session ended; output eval/runs/score-dev-fixed12-flash-tuned.ragas-gemini-3.8-flash.csv/.json. Next: compare with the mini run, hand-check the lowest items, record as R133.
- Open levers: multi-act retrieval (0.59 at 12) is the biggest measured gap. Paid calls only with owner approval and a printed token estimate. Owner's OpenAI balance about $0.44 after the mini RAGAS run.
- Lessons: never sync before measuring; copy the vector column before any sync; check the baseline reproduces before comparing; rtk compresses git diff output (use `rtk proxy git diff` for patches).
- 29 Nov R133: Gemini RAGAS done: faithfulness 0.936, relevancy 0.839 (79/78 of 80 scored). Next: hand-check s3-c08 (0.00), s2-d10, s1-a06, s2-d13, s3-d05, s3-l13.
- 29 Nov: RAGAS gold-review candidates checked: s2-b08 add lex-6266709/pril-5/p-14 (candidate, gold-v1.1-candidates.md); s2-a07 no gold change, retrieval miss of neighbour p-2.
- 29 Nov: s2-b08 p-14 was already labelled extra-valid in eval/golden/equivalents-dev.jsonl; no gold change made.
- 29 Nov: hand check of 6 lowest RAGAS faithfulness: 5 judge errors, 1 real (s2-d10 own arithmetic). Next lever: multi-act retrieval (0.59 at 12), not started. Notes and RAGAS CSVs not committed (commit was blocked by the permission check).

### R134 multi-act missing-act diagnosis, 29 Nov, free

Fresh reproducible dev-only search ranking: `eval/rank-dev-r133-baseline.jsonl`, 176 answerable rows, cached `gemini-embedding-2:1536` query vectors, local Postgres only, cross-encoder disabled. It reproduces the committed baseline exactly: gold@12 0.735 overall, 0.588 on 74 multi-act items, 0.841 on 102 single-act items; @30 is 0.831 / 0.728 / 0.906. No source, vector, index, or database row was changed.

`eval/multi_act_diagnosis.py` and `reports/multi-act-diagnosis-r133.md` diagnose required acts rather than only provisions. The 74 multi-act items require 173 gold-act appearances. Forty-seven are absent from top 12: 18 first occur at ranks 13-30, 23 at rank 31 or later, six absent from the ranked pool. `lex-2876352` (Customs Code) is missing 12 times; `lex-6524632` accounts for six but is explicitly repealed and therefore a corpus-gap/reporting issue, not a retrieval target. The largest top-12 slot-taking acts are 3916470 (57), 2815342 (36), 4587239 (30), 451458 (24), and 6845307 (22).

Interpretation: another generic quota or score-only top-12 rearrangement cannot address the majority of misses and is already dropped. Next pre-registered free arm: use a read-only act-centroid auxiliary search from existing Gemini chunk vectors, add the best provision from its strongest unrepresented act, and replace only rank 12. Keep only if paired grouped 95% CI is wholly above zero on dev gold@12 and single-act change is not negative beyond noise. Do not run a paid call, sync, or DB write.

### R135 act-centroid auxiliary retrieval, 29 Nov, free, dropped

Pre-registered arm: mean existing Gemini chunk vectors by act, select the highest-scoring act absent from top 12, retrieve its best provision with the same cached query vector, and replace only rank 12. This is not an act quota and uses only read-only local SQL. Keep rule: grouped paired 95% CI wholly above zero on dev gold@12, with no single-act loss beyond noise.

Result on the frozen 176-row R133 baseline: overall 0.735 to 0.729, delta -0.006 (CI -0.015 to +0.003); multi-act 0.588 to 0.581, delta -0.007 (CI -0.024 to +0.009); single-act 0.841 to 0.836, delta -0.005 (CI -0.014 to +0.005). Dropped. Eval code and its test were deleted the same day. Saved output: `eval/runs/act-centroid-r135.jsonl`; diagnosis report: `reports/multi-act-diagnosis-r133.md`. No source, vector, index, or database row changed.

### R136 Decide-stage loss audit, 29 Nov, free

Read-only report of the saved `eval/score-dev-fixed12-flash-tuned.jsonl` trace, not a current-pipeline baseline. In 149 answerable rows, gold recall is pool 0.802, shown top-12 0.747, selected by Decide 0.661, and cited 0.630. Multi-act: 0.679 / 0.611 / 0.520 / 0.466. Single-act: 0.905 / 0.861 / 0.780 / 0.768. There are 36 gold provisions already shown but not selected across 26 questions. Thirteen questions have an empty selection when Decide emitted `not_found` or `clarification_needed` despite shown answerable evidence. 27/36 misses omit the gold act completely; 23/36 belong to multi-act items. The rest are mostly wrong neighbour or companion provisions selected within the gold act. This confirms Decide is an independent bottleneck. No code or model call occurred.

### R137 repealed-gold audit, 29 Nov, free

Dev and val only, test not read. The complete seven-row `lex-6524632` set is now written into `research_notes/Gold corrections and bottlenecks/gold-v1.1-candidates.md` with question, cited point, 26 Mar 2026 lost-force date, successor evidence, and candidate action. Five have a successor provision in research-only `lex-8096631`, one needs an independent current authority, and one asks for a superseded workflow. Because `lex-8096631` is deliberately absent from normal retrieval, none is a current retrieval target and no gold file was edited. `lex-1912510` and `lex-828392` are repealed but have zero dev/val gold citations.

### R138 hand review of 13 false Decide stops, 29 Nov, free

Read the saved question, output, and shown gold evidence for every answerable row with an empty Decide selection. Seven are conditional answers Decide treated as ambiguity or absence: s4-g02 (same 15-day rule), s2-b21 (general restriction plus medicine exception), s3-b13 (common accident duties), s1-b19 (AEO 30 days and no interest), s1-b17 (three or five years by removal ground), s2-d19 (hide category rates), and s4-f08 (potato period codes). Five need evidence that was not shown: s2-b14 (toy applicability/companion rules), s3-a25 (chemical and escort conditions), s3-h09 (preliminary-information details), s2-a16 and s1-b06 (the rate). s1-b10 is neither: its shown appendix has no literal `автоклав`, so it is a gold/chunk-granularity candidate.

One proposed, unimplemented Decide change: conditional-answer-first. Decide selects evidence and answers with labelled branches when every material alternative and outcome is shown; it asks back only when a necessary branch is not answerable from shown evidence, and says not-found only when the required fact, including a number/date, is absent. Later fixed-context dev keep rule: grouped paired selected-gold recall 95% CI wholly above zero; no wrong-status increase; non-gold selections at most +0.25 per answerable item; and no status-accuracy loss on F or G separately. The saved trace is 23/23 correct F and 11/18 correct G, so any F loss fails and G must remain at least 11/18. Confirm on val before an end-to-end run. No API call or code change.

### R139 pool-loss shape and citation-precision audit, 29 Nov, free

Same older saved dev trace, 149 answerable rows. Of 120 gold provisions absent from the 30-provision pool, 78 have the gold act present but wrong provision and 42 have the act absent. At question level: 29 provision-only, 15 act-only, 10 mixed. Single-act is 16 provision versus 3 act-absent provisions; multi-act is 62 provision versus 39 act-absent. Top missing acts: Customs Code 2876352 (21), 5429990 (13), 249633 (7). This says single-act work should target provision ranking, while multi-act needs both act coverage and provision ranking.

Citation precision audit: 84 non-gold citations in answerable rows, 50 in a gold act but not within plus/minus two numeric provisions, 34 from a different act, zero close-neighbour swaps. Equivalents label 22 `same`/`extra-valid`, 13 `partial`, 17 `no`, and 37 are unreviewed. Do not call all 84 precision errors until the 37 are source-reviewed. No model, source, or database change.

### R140 Customs Code strictness, cite-stage, and F/G audit, 29 Nov, free

Hand-read the 12 multi-act rows where fresh search misses Customs Code `lex-2876352`: it is essential complementary evidence in 8 (`s2-a01`, `s3-b13`, `s2-d10`, `s1-a02`, `s0-06`, `s2-d14`, `s2-d24`, `s2-c09`) and supporting context in 4 (`s1-a05`, `s2-b14`, `s3-h09`, `s2-b09`). Most Code loss is therefore genuine retrieval loss; the four supporting cases are a future gold-strictness review queue, not a gold change.

Cite stage: 19 selected gold provisions were not cited across 13 answered rows: s3-a17 (2), s1-a04, s2-d08, s3-c07 (2), s2-d06, s3-g06, s3-l13 (4), s3-c10, s2-b11 (2), s2-b06, s2-b15, s2-c02, s3-h13. It is smaller than the upstream losses and has no single shared pattern. F/G: all 23 F items are correctly `not_found`; seven G items are wrong status (s4-g03, s3-a21, s2-a20, s2-d20, s0-12, s0-13, s2-c20). Keep the separate F/G no-loss gate for any Decide prompt test. No model, source, or database change.

### R141 in-act pool-miss diagnosis and registered rescue arm, 29 Nov, free

Saved 30-pool has 78 gold provisions whose act is present but provision absent. Read-only diagnosis: 24 within-three structural neighbours, 19 same structural section farther away, 15 other in-act, 10 different annex, 8 very short, 2 very long. Full per-miss act rank, restricted in-act vector rank, structure, and length data: `reports/in-act-pool-diagnosis-r141.md` / `.json`. Do not retry dropped neighbour bonus or expansion.

Registered candidate: for acts already in top 12, find their strongest unshown provision using the existing cached-vector in-act search; choose the strongest proposal across those acts and replace only the weakest shown provision from that same act. This preserves per-act slots and is not quota/diversity/centroid/neighbour scoring. First rerun same-code cross-encoder-off Gemini baseline and require exact top-12 reproduction. Keep only if grouped paired dev gold@12 95% CI wholly above zero and single-act CI lower bound >= -0.010. Dev only, no val, no paid calls, no database write.

Baseline rerun completed 176/176 cached-vector rows and reproduced every R134 top-12 list exactly. The registered rescue arm changed all 176 lists and failed: gold@12 0.735 to 0.727, delta -0.008 (CI -0.023 to +0.007); single-act +0.000 (CI -0.022 to +0.023). Dropped. Eval arm code/test deleted the same day. Saved local arm trace: `eval/runs/in-act-rescue-r141.jsonl`. Interpretation: a broad label-free in-act vector sidecar cannot distinguish a needed companion from another close provision.

### R142 label-free Customs Code sidecar trigger screen, 29 Nov, free, dropped before run

Trigger discovered Code acts from corpus title metadata, then required no Code act already in top 12 plus an explicit Customs Code mention in a shown non-Code provision. No golden label, item ID, or Lex ID is hard-coded; only `lex-2876352` is dynamically discovered. It fires on 18/176 dev questions, 10 single-act and 8 multi-act, above the pre-set maximum 16 (2x the eight theoretical essential-miss targets). It reaches only one essential target, s3-b13, so maximum trigger-specific gain is one item. Drop without building/running a sidecar. No val, paid call, code, or DB change.

### R143 exact fixed-context Decide token count, 29 Nov, no generation

Gemini `countTokens` exact input totals for the 190 saved fixed-context dev prompts: baseline 1,250,436 input tokens, $0.937827 input cost; conditional-answer 1,263,166, $0.947375. Combined: 2,513,602 input tokens, $1.885202 input cost. At a registered 320 output-token ceiling per Decide call, each arm has 60,800 output tokens / $0.228000 maximum, so both-arm maximum is $2.341202. Output tokens cannot be exact before generation. Reports: `reports/decide-token-count-r143-baseline.json`, `reports/decide-token-count-r143-conditional.json`. Conditional prompt examples are invented storage cases; test excludes target terms nuclear material, toys, seals, hides, potatoes. No eval run yet.

Approved-run keep rule is frozen: selected-gold recall grouped paired 95% CI wholly above zero; F stays 23/23; G stays >=11/18; non-gold selections +0.25 or less per question. Dev only, no val without a separate decision.

### R144 multi-query legal rephrasings, 29 Nov, dev, Google $0.095807, kept

Owner approved one paid run, cap $0.15. `eval/multiquery.py` (count / alts / embed / rank / test), prompt `eval/prompts.MULTIQUERY`, settings `MULTIQUERY_*` in `eval/settings.py`, test `tests/test_multiquery.py`. Flash wrote 3 legal rephrasings of the saved rewrite per dev row, saved to `eval/runs/multiquery-alts-dev.jsonl`, and embedding-2 vectors were cached. The base query (raw last turn) and the rephrasings each get a keyword list and a vector list, fused with the app RRF (k=60, weights 1:3), cross-encoder off. The base rerun matches the R133 top-12 set on 176/176 rows (s1-b14 has a tie swap at ranks 9 and 10, gold@12 unchanged).

gold@12 0.735 to 0.817, +0.082 (CI +0.046 to +0.118); multi-act 0.588 to 0.664, +0.076 (CI +0.032 to +0.121); single-act 0.841 to 0.928, +0.086 (CI +0.033 to +0.139). Frozen keep rule PASS. Caveat from a free control: the rewrite alone gives 0.786, so over rewrite search the gain is +0.031 (CI +0.002 to +0.060) and multi-act +0.040 (CI +0.000 to +0.081). Cost: Flash 27,077 in + 19,310 out = $0.092720; embeddings 20,577 tokens = $0.003087. Not committed. Val confirmation followed (R145).

### R145 multi-query val confirmation, 29 Nov, val, Google $0.031629, dropped

56 val rows, same arm as R144. Keep rule set before the run: multi minus base + rewrite overall CI wholly above 0. gold@12: raw 0.716, rewrite 0.661, base + rewrite 0.708, multi 0.657. Multi minus base + rewrite -0.050 (CI -0.116 to +0.015); multi-act -0.012 (CI -0.096 to +0.072); single-act -0.083 (CI -0.179 to +0.013). FAIL, dropped. On val the rewrite searches worse than the raw turn, the reverse of dev. Code was never committed; it was deleted from eval/ and a copy is kept at `research_notes/multiquery-r144-r145-dropped.py.txt`. Saved outputs kept in eval/. Cost: Flash 8,760 in + 6,409 out = $0.030604, embeddings 6,837 tokens = $0.001026. R144 + R145 total $0.127436. Do not retry multi-query rephrasing without a new idea. Open lever: the rewrite vs raw-turn direction differs between dev and val, worth a free look.

## Product backend for the web app, 4 Dec 2026 (uncommitted, awaiting owner's commit OK)

- `app/api/`: API v1 under `/api/v1` matching `customs-rag-ui/api/openapi.yaml`. Email-code sign-in (codes HMAC-hashed, 10 min, 5 tries, 60 s resend), sessions in Postgres (sha256 of cookie token, httpOnly, SameSite=lax, path /api) with X-CSRF-Token on writes, chats, messages with citation snapshots (act title, пункт text, status, entry date), feedback, account delete (also deletes LangGraph checkpoints). Tables in `sql/app.sql`, created at startup.
- Per-user OpenRouter key: pasted (checked free with OpenRouter `GET /key`) or OAuth PKCE (`/openrouter/connect`, `/callback`); Fernet-encrypted (`KEY_ENCRYPTION_KEY`). `app/keys.py` holds the request's key in a ContextVar; `app/graph.py` LLM clients and `embed_gemini` OpenRouter route read it, env key when unset (CLI, eval).
- Limits in memory (`app/api/limits.py`): 10 questions per user per minute, 20 sign-in calls per IP per 10 min. CORS only for APP_URL. Legacy `POST /ask` only with APP_ENV=dev.
- Docker: `Dockerfile`, compose profile `api`, corpus dump via `sql/dump_corpus.sh` and restore on first DB init (`sql/restore_corpus.sh`; CSV round trip checked on a temp DB). Image build not tested: Docker daemon was off.
- Required env: APP_SECRET, KEY_ENCRYPTION_KEY, APP_ENV=dev locally (MAIL_BACKEND=log prints codes to the log; production needs a mail backend, not built). Tests: `tests/test_api.py` with `tests/fake_store.py`, 102 pass.
- UI repo: `npm run dev` proxies /api to :8000; `npm run dev:mock` keeps MSW. Real sign-in checked in the browser.
- Open: BE-03 Google sign-in (needs OAuth client), real mail service, BE-02 data (about 120 of 301 act titles are Uzbek Cyrillic, 11,658 of 17,232 paths name no article). `eval.replay` on score-val-fixed12-flash38 misses the cache already at HEAD (stale since the OpenRouter switch).
- Later on 4 Dec: name (required) and surname (optional) via `PATCH /api/v1/me`, asked once after the first sign-in (UI /welcome); sessions renew at most once a day while used; citation `path` no longer repeats the act title. Owner chose password-free sign-in (email code + Google), no passwords.
- Later on 4 Dec (uncommitted): real progress while answering. `POST /api/v1/conversations/{id}/messages/stream` returns NDJSON events `stage` (understand, search, select, write, check from LangGraph task starts, `app/graph.py` STAGES) then `done` with the Exchange or `error`. UI reads it in `useAsk` and shows the step; old non-stream POST kept. UI sidebar has title search (client-side). Backend 107 tests, UI 46 unit + 18 e2e pass. Live check needs a backend restart.
