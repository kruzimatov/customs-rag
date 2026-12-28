# Handoff 26 Dec 2026: admin panel, document updates, deploy

Goal: by Mon 28 Dec the customs chatbot is a product the user can demo at a new job. An admin adds a new act or
updates a changed act from a web screen, sees a preview, publishes, and can roll back. The demo runs on one server
key with a daily cap, on the user's NEW Lightsail server.

Design doc (full detail): https://claude.ai/artifact/9yTDXdv5HhC4n7c5km4a44

## State on 26 Dec (checked)

- Backend `customs-rag`, branch main, last commit 501fbb2. Uncommitted: server-side Stop button
  (`app/api/chat.py`, `app/api/routes.py`, test in `tests/test_api.py`), plus research notes and eval runs.
  Ask the user before committing.
- Frontend `~/Desktop/Projects/customs-rag-ui`, main, clean (only `.vitest/` untracked). PRD/tickets in `docs/`.
- Corpus: 301 Markdown files in `md_files/`, Postgres `documents` + `chunks` (17.2k, vector column `embedding_gemini2`).
  `dump/` (chunks.csv.gz 134 MB, documents.csv.gz) restores it; `docker-compose.yml` loads it on an empty volume.
- Ingest today (CLI only): `ingest/lex_html.py` (saved lex.uz HTML to Markdown), `ingest/chunker.py` (one chunk per
  пункт, `chunk_file`), `ingest/load.py` (`sync` upserts one file's doc + chunks and keeps a vector when path and text
  are unchanged; `embed_missing` embeds the rest). Only one vector column exists now, so the old stale-column warning
  no longer applies, but still back up the DB before the first write.
- Web app API (`app/api/`): email code + Google sign-in, chats, NDJSON streaming, feedback, per-user OpenRouter key
  (encrypted). No roles. Schema in `sql/app.sql` (idempotent, run at API startup).
- Frontend `middleware.ts` hardcodes `BACKEND = 'https://reprise-contrite-shrank.ngrok-free.dev'`. Must point to the
  new server domain (or become a plain `vercel.json` rewrite, as its ponytail comment says).

## Progress (newest last)

- Design doc text is also in `~/Documents/Customs chatbot admin panel and document updates design.docx`
  (the artifact link is a Claude Doc owned by another account).
- Stop button committed on main (01f4bbe). Work now on branch `admin-panel` in BOTH repos, in the main folders
  (not the Hermes worktree). Working mode: autonomous loop from `~/Desktop/HivePass_Study/PROMPTS.md` section 5.
- Step 1 done (1639528): `sql/app.sql` adds `document_versions` (source also allows `import`; one published per
  act by a partial unique index), `jobs` (plus `created_at`), `users.role`, `messages.cost_usd`.
  `ingest/versions.py` (`Version` model, `version_of`, `python -m ingest.versions md_files`) imported 301 acts as
  version 1 into the local DB `customs_rag_1201`; rerun inserts nothing; every version matches a `documents` row.
  Backup before: `~/server-archive/customs_rag_1201-before-admin-2026-12-26.pgdump` (pg17 tools, 466 MB).
  Tests: 126 passed.
- Step 2 done (094e9f2): `ingest/lex_fetch.py` `fetch(url) -> (lex_id, markdown)`. lex.uz facts (checked from the
  Mac 26 Dec): each language is its own doc ID; `/ru/docs/ID` of an Uzbek original shows Uzbek text plus a
  "На русском" link to the Russian ID; the corpus keeps the ID of the page whose text it holds (e.g. 2978666 is the
  Russian page of Uzbek 2978664). New acts may have no Russian text yet (6832902: header only), so fetch refuses
  with "upload a Word file". Status and entry date come from `/ru/actinfo/card1/ID`. `lex_html.markdown` now takes
  page HTML and reads form, title, adopting body, number and date from the page (was hardcoded Uzbek decree
  metadata). `LEX_TIMEOUT` in config. Refetch of 2978666 vs corpus: 20/21 ids, 14 identical texts (diffs: «» spacing,
  signature no longer inside p-4, a real amendment in pril-1/p-6, annex intro missing). Not yet checked: whether
  the Lightsail server reaches lex.uz (no server yet).
- Step 3 waits for a sample Word file from the user; moved on to step 4 meanwhile.
- Step 4 done: `app/api/admin.py` (routes, every one behind `AdminDep` = role checked server-side),
  `app/api/documents.py` (add_link, add_markdown, preview with diff + warnings, publish job thread, retry),
  `app/api/admin_store.py` (SQL), `app/api/admin_schemas.py`. `User.role` and `Me.role` added (UI contract change:
  update openapi.yaml in the UI repo). New error codes `forbidden`, `invalid_document`. Startup marks
  queued/running jobs failed. `DAY_TIMEZONE` (Asia/Tashkent) in `app/api/settings.py`.
  Decisions: publish is ONE transaction (sync chunks, embed new ones, flip statuses) because the API refuses to
  start with any NULL vector; rollback = publish an older version (no separate route); fetch runs inside the
  request (2 to 3 s), so job kind `fetch` is unused; publish embeds with the server `OPENROUTER_API_KEY` (thread has
  no user key). Refactors: `chunker.chunk_text` (same output as chunk_file on all 301), `load.sync_doc`,
  `load.embed_in_transaction`; version INSERT for drafts no longer ignores conflicts (import keeps it).
  Checked on local DB: list 301 docs, draft + preview + publish + rollback of an unchanged 2978666 (0 embeds,
  chunks and vectors md5-identical), test rows removed. Tests: 139 passed. A real publish with changed text is a
  paid embed call (a few пункты, well under $0.01): not run yet.
- Step 5 done: `DAILY_LIMIT_USD` (0 = off) in `app/api/settings.py`; above 0 a user without a key asks on the
  server key (`OPENROUTER_API_KEY`), and startup fails if that key is empty. `app/api/cost.py` `CostMeter` sums
  OpenRouter's `usage.cost` per answer (calls without it counted and logged). Cost is stored in `messages.cost_usd`
  ONLY when the server key paid, so the limit counts server spend; `Store.server_cost_today()` per `DAY_TIMEZONE`.
  At the limit, or when OpenRouter answers 401/402 to the server key: 429 `daily_limit`. `Me.key.server` tells the UI
  no own key is needed. `graph.ask` takes `callbacks`. Not counted: query embedding cost (tiny). Unverified until
  one paid question: that OpenRouter really returns `usage.cost` through LangChain's `llm_output.token_usage`.
  Replay note: `python -m eval.replay eval/runs/score-val-fixed12-flash38.jsonl eval/golden/val.jsonl` stops on a
  cache miss at `rewrite`; score.py never calls `graph.ask` (the only graph change), so the cache was already stale.
- Step 6 done: `python -m app.api.make_admin email [--remove]` (user must have signed in once). Local
  test@example.com is admin now. Tests: 141 passed.
- Paid check done (user OK): one real question with `CostMeter` recorded $0.007806, 0 calls without usage.cost.
  So the daily limit counts real spend. Still set a credit limit on the key in OpenRouter.
- Admin texts from the backend (fetch errors, warnings, job errors) are Russian now (5abe7fe), like the UI.
- Step 7 done (customs-rag-ui, branch admin-panel, a6af776 + polish commit): `src/features/admin/` (Documents
  list with search, Add-by-link dialog, Preview with diff colours, warnings and sticky Publish, Document detail
  with history, hide/show, rollback, Jobs with retry and polling, Usage with today against the limit, Feedback),
  routes `/admin/*` lazy-loaded behind `RequireAdmin`, sidebar link for admins, `RequireKey` lets users in when
  `me.key.server`. UI is Russian only (the app has only `ru.ts`; the handoff's Uzbek/English note was wrong).
  `api/openapi.yaml` has the admin contract; `npm run api:types` regenerated `schema.d.ts`. Mock admin API in
  `src/mocks/admin.ts`. Checks: 70 vitest passed (4 new admin tests incl. add, preview, publish, rollback), oxlint
  clean, build ok; looked at desktop light and 390px dark in the mock app.
- Step 3 done (backend 2d893d4, UI 5fda7a3): lex.uz has "Сохранить в MS Word" at `/ru/docs/ID?type=doc`; that
  file is the page HTML (classes without lx_elem). `ingest/docx.py` takes a real .docx (stdlib zip + XML: text before
  the first all-bold paragraph dropped, first bold = title, ПРИЛОЖЕНИЕ + next bold = annex, other all-bold lines =
  headings so "Статья N"/chapters become structure, signature place/date/number dropped) or that HTML (through
  lex_html; its class match no longer needs lx_elem, web output unchanged on 3 saved pages). Admin gives the Lex
  ID; status and entry date from the act card when reachable. Route `POST /admin/documents/upload` (JSON base64);
  gate allows `MAX_UPLOAD_BYTES` (8 MB) on `/api/v1/admin/`. An existing act keeps its live title (Word titles are
  often in capitals). Checked: 2978666 docx = lex.uz text 20/20 пункты (+ annex intro); 6832899 42/43 ids. A Word
  upload of an existing act changes most paths (richer section headings), so it re-embeds that act (< $0.001).
  Samples: `research_notes/word-samples/`. UI: dialog switch "По ссылке" / "Файлом Word" + Lex ID.
- UI `middleware.ts` now proxies to Vercel env `BACKEND_URL` (c1103bc); Vercel also needs `PROXY_SECRET`.
- Server: user chose their own main-server (35.168.92.96, shared with 4 sites; academy server not to be used).
  Checked 26 Dec: 1.9 GB RAM (831 MB available), 2 GB swap, 46 GB disk free, no Docker, no Postgres, nginx +
  certbot present, MySQL running. Plan: native Postgres + pgvector (no Docker, saves RAM), venv, systemd
  `customs-rag` on 127.0.0.1, nginx site + Let's Encrypt on a subdomain. Waiting: subdomain + DNS A record, OK to
  install Postgres on the shared box, Vercel project.
- Deploy on main-server, done so far (26 Dec): user confirmed their own server (the academy server holds the
  current live copy; never touch it). Installed `postgresql` 18.7 + `postgresql-18-pgvector` + `python3-venv`.
  Code copied with `git archive admin-panel app ingest sql requirements.txt` (NOT pushed: origin is the academy
  GitHub, permission pending) to `/var/www/customs-rag/app` (`REVISION` file = commit). venv on Python 3.14 at
  `/var/www/customs-rag/venv`. DB `customs_rag`, role `customs_rag`, password in `/var/www/customs-rag/.db-password`
  (600). Loaded schema.sql + app.sql, then documents, document_versions (pg_restore data-only) and chunks with ONLY
  the 6 app columns (the local DB still has 3 old vector columns: embedding_large, embedding_large_v2,
  embedding_gemini; the handoff line saying one column was wrong). 301 docs, 17,232 chunks all with vectors,
  319 MB. `.env` (600) has fresh APP_SECRET, KEY_ENCRYPTION_KEY, PROXY_SECRET, SEAL_PRIVATE_KEY, the OpenRouter
  key, DAILY_LIMIT_USD=2; public seal key in `/var/www/customs-rag/seal-public-key.txt`. Empty and required:
  SMTP_USER, SMTP_PASSWORD (production refuses to start without them), APP_URL (web app domain). Smoke test:
  /health ok, /api/v1/me 403 without proxy secret, about 170 MB RSS. systemd `customs-rag.service` on
  127.0.0.1:8760, MemoryMax=600M, installed but disabled/not started. Nightly `backup.sh` cron 03:30 keeps 7
  days in `backups/`; test restore into a scratch DB gave 301/17232/301, then dropped.
  INCIDENT: the rtk hook rewrote `grep` and printed part of the OpenRouter key in the session; user told to
  rotate the key (both .env files). Use `/usr/bin/grep` on secret files.
  Moving to the academy server later: `pg_dump` the whole DB and restore; do not rebuild from the repo dump.
- Left: step 8 deploy (needs server address, size, domain; frontend
  `middleware.ts` still points at the old ngrok URL), step 9 rehearsal. Pick a demo act that HAS Russian text on
  lex.uz (new acts often do not), or use Word upload.
- Note: once the admin panel is live, `document_versions` is the source of truth. Do not rerun
  `python -m ingest.load md_files` on the server: it would overwrite published versions with the old files.

## Plan (build in this order, offline tests each step, no paid calls without approval)

1. `sql/app.sql`: table `document_versions` (id, lex_id, version, markdown, sha256, status draft|published|superseded,
   source lex_url|docx|import, created_by, created_at, published_at); table `jobs` (id, kind fetch|publish,
   version_id, state queued|running|done|failed, progress, error, created_by, started_at, finished_at);
   `users.role` text default 'user'; `messages.cost_usd` numeric. One-off import of the 301 `md_files/` as version 1.
2. `ingest/lex_fetch.py`: lex.uz link to Markdown, reusing `lex_html.extract/markdown`. Check that the Lightsail
   server can reach lex.uz; if blocked, accept an uploaded saved HTML page instead.
3. `ingest/docx.py`: .docx to the same Markdown shape (ask the user for a sample file).
4. `app/api/admin.py` (thin routes, role checked server-side via a `Depends`) and a small service module:
   - add (link or upload) creates a draft version
   - preview = run the chunker in memory; diff vs live chunks by id (added, changed, removed); warnings
     (inferred numbers, very long пункты, empty doc, status repealed)
   - publish = job thread runs the existing `sync` for that one act, then `embed_missing` for its lex_id
   - rollback = publish an older version; hide = `documents.searchable = false` (never hard delete)
   - jobs list + retry; usage per day; feedback list (thumbs down, not_found)
   Jobs run in a thread inside the API process. No queue server.
5. Server key: if the user has no key, use `OPENROUTER_API_KEY` from `.env`. `DAILY_LIMIT_USD` in config: refuse
   with a clear error once today's sum of `messages.cost_usd` reaches it. User also sets a credit limit on the key
   in OpenRouter. Backup model deferred.
6. Make-admin CLI: `python -m app.api.make_admin email`.
7. Frontend `/admin` (route guarded, but the server is the real check): Documents list, Add/update with preview and
   diff, Document detail with history and rollback, Jobs, then Usage and Feedback. Meet `ui-quality-bar` (pro UI,
   Uzbek/English i18n as the rest of the app).
8. Deploy on the new Lightsail server: Docker, `docker compose --profile api up -d`, nginx + Let's Encrypt on a
   subdomain, new secrets (`APP_SECRET`, `KEY_ENCRYPTION_KEY`, `PROXY_SECRET`, seal key pair, `POSTGRES_PASSWORD`),
   nightly `pg_dump` copied off the server and one test restore. New Vercel project: `PROXY_SECRET`,
   `VITE_SEAL_PUBLIC_KEY`, backend URL.
9. Rehearse: add one new act, update one changed act, roll back, ask a question that cites it.

## Waiting on the user

- New Lightsail server address, size (2 GB RAM minimum), region; domain/subdomain.
- Sample Word file.
- OK to commit the Stop button work.
- Permission from the academy to reuse the frontend code.

## Rules (from AGENTS.md and the user)

- Explain what and why before writing code; ask before each new file or function. Talk in plain English.
- Never access the academy server (100.100.2.30). Never use the Virginia box (Kitobon Postgres) for this.
- Paid API calls only after a cost estimate and a yes. No heavy local model work on the Mac.
- Commit only when the user says, max 5 a day, no AI attribution lines. No em dashes.
- Update this handoff file after each step.

## Open-models mode (27 Dec, for the new employer's "no online models" question)
- No Gemini, GPT or OpenRouter. Answers: Qwen/Qwen3-30B-A3B-Instruct-2507-FP8 on vLLM, Modal L40S (`gpu/llm.py`, app customs-rag-llm, URL kruzimatov--customs-rag-llm-serve.us-east.modal.run, guarded by LLM_API_KEY, 401 without it, stops after 5 idle min). Embeddings: BAAI/bge-m3 on the existing Modal embedder, new column `chunks.embedding_bge_m3 vector(1024)` filled for all 17,232 (local DB only, no HNSW index; seq scan is fine at this size).
- Switch: `set -a; . ./.env.local-models; set +a` before any command (file is gitignored, holds LLM_API_KEY; main .env untouched). Includes DAILY_LIMIT_USD=1 so web users need no own key.
- Measured, dev first 20: Qwen F1 0.57, status 0.70, retr@8 0.79; Gemini (r167 base, same 20) F1 0.73, status 0.85, retr@8 0.82. Simple single-act questions (types A, F, H) 1.00 on both; multi-act (C, G) weaker. Retrieval is about level; the loss is in the decide/answer step. "пошлина?" got an answer instead of a clarification. n=20, noisy.
- bge-m3 retrieval (dev 176): any gold пункт in top 8 for 80%, top 30 for 90% of questions (not directly comparable with recorded Gemini per-пункт numbers).
- Modal cost 27 Dec: llm $1.10 + embedder $0.68, all covered by credits, billed $0.00. Cold start ~2 to 5 min: warm up with a `curl -L` to /v1/models before a demo.
- Not done: gpu/llm.py and the .gitignore line are uncommitted; production server still on Gemini.
- Web app checked locally in open-models mode (27 Dec): sign-in (code from API log, APP_ENV=dev), question answered with 10 sources, follow-up answered warm in under 40 s, admin documents list loads. Cold start of both GPUs made the first answer take several minutes. Fix committed: a user's saved OpenRouter key went to Qwen (401); keys.openrouter now gives it only to steps whose key env is OPENROUTER_API_KEY_ENV.
- Caveat: publishing in admin while in open-models mode embeds only embedding_bge_m3; back in Gemini mode the API refuses to start until the new пункты get Gemini vectors.
- Landing page still says "Свой ключ OpenRouter"; wrong in open-models mode.

## Admin console as its own app (28 Dec, ~03:30)
- Backend 5d698dd: GET /admin/overview?days, GET/PATCH /admin/users/{id} (role, block; never your own account), GET /admin/audit, GET /admin/feedback?kind=all|down|unanswered (with user email and cited sources). sql/app.sql adds users.blocked_at and audit_log (applied locally only; run sql/app.sql on any server DB BEFORE deploying this code, or sign-in fails). Blocked users lose sessions and cannot sign in (email or Google). Audit written on draft added, published, publish failed, hidden, shown, role changed, blocked, unblocked. 153 tests.
- UI 7b914ec: /admin is a separate shell (src/app/layout/AdminLayout.tsx): Обзор (KPIs, per-day status chart, unanswered, recent actions), Документы (table, filters, sort, paging), Качество ответов, Пользователи, Задачи, Журнал действий, Расход. Chat sidebar shows only a shield icon for admins. Admins land in /admin after email sign-in. Textarea scrollbar fix. 74 tests, lint, build clean; checked in browser desktop light, phone dark, no horizontal overflow.
- Rollback point: tag demo-safe in both repos (backend 9e22c7c, UI 99f5d53).
- Local dev now: API on 127.0.0.1:8010 (port 8000 is taken by the HivePass Docker API), UI started with API_PROXY_TARGET=http://127.0.0.1:8010.
- Deploy to Lightsail waits on the user: subdomain A record to 35.168.92.96, SMTP in server .env, model choice (open models need a separate Modal token on the server; Gemini needs a funded, rotated OpenRouter key).

## Demo UI fixes (28 Dec, ~04:10, customs-rag-ui admin-panel, uncommitted)
- Chart: "Без ответа" grey (--viz-not-found), dashed gridlines at max and half with labels.
- Overview cost hint says users' own keys are not counted. Documents column "Обновлён" renamed "Опубликован" (live version's publish time). Whole table row opens the act (stretched link, keyboard unchanged).
- 74 tests, lint, build clean; checked in browser.
- Still open from review: seeded demo users/feedback (broker@demo.local, timur@demo.local) make "Полезность" not a real metric; repealed act 6524632 is searchable; brand name in English.
- Repealed acts were already out of answers (retrieval, RETRIEVE_REPEALED=0); only the admin label was wrong. Document page now says "Не используется в ответах: утратил силу" for repealed acts (UI, uncommitted).
- Update-check button NOT built. Tested lex_fetch against live chunks (28 Dec): 115 of 301 acts have Uzbek titles; sampled 23 of them (3 by hand + 20 by md5 order): 0 fetched, lex_fetch follows to a Russian page with no text and fails. 2978666 fetched fine but its lex.uz title changed, so all 20 пункт paths differ (6 texts really differ). A checker needs per-language fetching and a title-insensitive compare. Demo "add by link" with 2978666-like acts, not Uzbek-titled ones. Control: 10 of 10 Russian-titled acts fetched.

## Deploy (28 Dec, ~05:10 Tashkent)
- Lightsail main-server firewall: SSH port 22 open to all IPs (user's request). Password login is off (key only); fail2ban installed (sshd jail, 5 tries, 1 h ban).
- Backend admin-panel 5d698dd in /var/www/customs-rag/app (previous copy in app.prev); deps installed; sql/app.sql applied (audit_log, users.blocked_at); backup taken first.
- nginx site customs-rag: https://35-168-92-96.sslip.io -> 127.0.0.1:8760, Let's Encrypt cert, body limit 12m.
- Vercel project customs-rag-demo (team khayrullos-projects): https://customs-rag-demo.vercel.app, env BACKEND_URL, PROXY_SECRET, VITE_SEAL_PUBLIC_KEY. Deployed from a copy of the local UI (admin-panel + uncommitted UI fixes). Old customs-rag-ui project untouched.
- Web app address https://customs-rag-chatbot.vercel.app (domain on project customs-rag-demo); server .env APP_URL set to it. Service customs-rag still NOT started: needs SMTP_USER/SMTP_PASSWORD and a rotated OpenRouter key from the user. Start: sudo systemctl enable --now customs-rag; then make_admin for the user's email.
- rtk swallows piped/redirected ssh output (and scp into scratchpad came out empty); move secrets with a python subprocess script instead.
- 28 Dec ~05:20: user filled SMTP and a new OpenRouter key (limit $4, account credit $2.42 left). Service customs-rag enabled and running; Gmail SMTP login ok; Vercel -> API ok (401 unauthenticated without sign-in, 403 direct without seal). Server smoke run of app.graph demo questions answered with citations (Gemini mode, about $0.03). Left: user signs in once, then `cd /var/www/customs-rag/app && ../venv/bin/python -m app.api.make_admin EMAIL` (with ../.env loaded); live rehearsal.
- Copied answer text no longer repeats the act title for acts without chapters (UI answer.ts + test, uncommitted); redeployed to Vercel 28 Dec ~05:40.
