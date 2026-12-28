# Handoff 28 Dec 2026: customs chatbot is live

Read this first. Older detail: `research_notes/HANDOFF-2026-12-26-admin.md` (build log, design decisions).

## What is live

| Part | Where |
|---|---|
| Web app | https://customs-rag-chatbot.vercel.app (Vercel project `customs-rag-demo`, team khayrullos-projects) |
| API | https://35-168-92-96.sslip.io (nginx + Let's Encrypt) -> 127.0.0.1:8760 |
| Server | AWS Lightsail main-server 35.168.92.96, Ubuntu, 2 GB RAM, shared with 4 other sites |
| Admin | xayrullo.hbai@gmail.com (role admin) |
| Models | Gemini mode via the server OpenRouter key (limit $4; about $2.40 account credit on 28 Dec), DAILY_LIMIT_USD=2 |

Checked 28 Dec: sign-in by email code, answers with citations, new act 7934918 added by link and published live, citations correct.

## Server access

```
ssh -i ~/Downloads/kitobon_pem_login.pem ubuntu@35.168.92.96
```
- SSH port 22 is open to all IPs (user's choice, 28 Dec). Password login is off (key only); fail2ban sshd jail (5 tries, 1 h ban).
- Shared box: never touch other sites' files, run `sudo nginx -t` before any reload, restart only `customs-rag`.

| Thing | Path / command |
|---|---|
| Code (backend, branch admin-panel 5d698dd) | /var/www/customs-rag/app (`REVISION` = commit), previous copy in app.prev |
| venv (Python 3.14) | /var/www/customs-rag/venv |
| Settings and secrets | /var/www/customs-rag/.env (600). Never print it; edit single lines with sed or let the user edit |
| DB | native Postgres 18 + pgvector, db `customs_rag`, role `customs_rag`, password in /var/www/customs-rag/.db-password |
| Service | `sudo systemctl status|restart customs-rag`, logs `journalctl -u customs-rag -n 50` (MemoryMax 600M) |
| nginx site | /etc/nginx/sites-available/customs-rag (body limit 12m) |
| Backups | cron 03:30 `backup.sh`, 7 days in /var/www/customs-rag/backups; restore tested 26 Dec |
| Make admin | `cd /var/www/customs-rag/app && set -a && . ../.env && set +a && ../venv/bin/python -m app.api.make_admin EMAIL` (user must sign in once first) |

## How to deploy a change

Push to `main` of kruzimatov/customs-rag (private, folder `~/Desktop/Projects/customs-rag-app`, `backend/` + `frontend/`, both histories kept). Do all work there; the old folders customs-rag and customs-rag-ui point to the academy GitHub and no longer deploy.

Backend: `.github/workflows/deploy-backend.yml` runs on pushes that change `backend/` (or by hand: Actions tab, Run workflow). Job `test` runs the offline pytest suite; job `deploy` then SSHes in with a key locked in authorized_keys to `command="sh /var/www/customs-rag/repo/backend/deploy.sh",restrict`. deploy.sh: backup.sh, fetch origin/main, check out, pip install, sql/app.sql, restart, poll /health 60 s; on failure it checks out the previous commit and restarts. Deployed commit in /var/www/customs-rag/REVISION. A change to deploy.sh itself takes effect from the next deploy. By hand on the server: `sh /var/www/customs-rag/repo/backend/deploy.sh`.
Checked 28 Dec: push af21c43 deployed by itself (tests, backup, restart, /health ok); Vercel skipped both backend-only pushes (Ignored Build Step `git diff --quiet HEAD^ HEAD -- .`). The first frontend push will be the first Vercel build from the repo: check it turns Ready.
- Server checkout: /var/www/customs-rag/repo (read-only deploy key ~/.ssh/customs_rag_deploy, Host alias github-customs-rag); `app` is a symlink to repo/backend; app.prev = the last copied release (28 Dec).
- GitHub secrets: DEPLOY_SSH_KEY, DEPLOY_KNOWN_HOSTS, DEPLOY_HOST. Rotate: new key pair, replace the secret and the authorized_keys line.

Frontend: Vercel project customs-rag-demo (customs-rag-chatbot.vercel.app) builds `frontend/` on every push to main. Vercel env (production): BACKEND_URL, PROXY_SECRET (= server .env), VITE_SEAL_PUBLIC_KEY (= /var/www/customs-rag/seal-public-key.txt).

## Project guide

Interview and demo explainer (architecture, pipeline, security, models, deploy, paid vs free, local setup, results, Q&A): https://claude.ai/artifact/3yrqj952FoeJ3US65UXSVL (private, 28 Dec). Source file in the session scratchpad; update it when the setup changes.

## 28 Dec later

- Google sign-in on: user created the OAuth client (redirect URI https://customs-rag-chatbot.vercel.app/api/v1/auth/google/callback) and put GOOGLE_CLIENT_ID/SECRET in the server .env; service restarted, login redirect checked. If the consent screen is in Testing, only listed test users can sign in.
- Version page (777adfe): a published version shows its whole text with search; first Vercel build from GitHub turned Ready.
- Live DB has only 2 questions, so the quality page is empty there (demo activity was local only).

## 28 Dec: live switched to open models

- Live since about 10:18: Qwen3-30B-A3B (Modal app customs-rag-llm, L40S, MODAL_LLM_IDLE=3600 for the demo) + Qwen3-Embedding-8B (app customs-rag-embedder-qwen, L40S, 1 h idle, column chunks.embedding_qwen3_8b, 1024 dims cut from 4096, query instruction EMBED_QUERY_PREFIX). MAX_OUTPUT_TOKENS=2000. Server .env: open-model keys appended after a comment line; Gemini settings in /var/www/customs-rag/.env.gemini-backup (switch back: cp it to .env, restart). bge-m3 column also filled on the server.
- The user's Modal token is on the server (~/.modal.toml, 600) at their request; it controls the whole Modal account. After the demo: idle back to 300 s, or stop apps if Modal is no longer used; consider a server-only token; set a Modal spending limit.
- Checked on the server: currency question answered in 13 s with a citation, plov not_found in 3 s.
- Code (b24fdf4): Qwen3-Embedding support, Qwen3-Reranker branch in gpu/reranker.py, multi-GPU and per-app vLLM version in gpu/llm.py (settings travel in the image env), Decide asks back only when needed, output-cap overflow counts as nothing found (LENGTH_FAILURES), admin page О проекте (frontend/src/features/admin/project-facts.ts holds the numbers).
- Measured (20 dev questions, citation F1 / right status): Gemini 0.73/0.85, Qwen3-235B 0.66/0.75 (4 x H100, stopped), Qwen3-Next-80B 0.65/0.80 (2 x H100, app customs-rag-llm-mid, stopped; needs MODAL_LLM_VLLM="vllm==0.11.0,transformers==4.57.1"), Qwen3-30B 0.55/0.75 (new prompt, bge-m3 search). Search, gold in top 8 of 176 dev: Gemini 93%, Qwen3-Embedding-8B 88%, bge-m3 + bge-reranker 86%, bge-m3 80%. Qwen3-Reranker-4B check was still running.
- The 30B looped to the 8000-token cap on one question with Qwen3-Embedding context; fixed by the guard plus the 2000 cap.
- Guide HTML with the dashboard chapter: ~/Desktop/customs-rag-guide.html (user publishes it with another Claude; my artifact was deleted).

## 28 Dec 10:40: embedder back to bge-m3

- Live now: Qwen3-30B (customs-rag-llm, 1 h idle) + bge-m3 (customs-rag-embedder, 1 h idle), no cross-encoder. Measured end to end with the 30B on 20 dev: Qwen3-Embedding F1 0.47 vs bge-m3 0.55 (per-question CI -0.17 to -0.01), right status 0.80 vs 0.75. Qwen3-Embedding vectors stay in chunks.embedding_qwen3_8b; to switch back set EMBED_MODEL/EMBED_COLUMN/MODAL_EMBED_APP/EMBED_QUERY_PREFIX in the server .env (see the comment lines there).
- Stopped: customs-rag-llm-big, customs-rag-llm-mid, customs-rag-embedder-qwen, both reranker apps. Qwen3-Reranker check was cut (user: not needed now).
- After the demo: set MODAL_LLM_IDLE / MODAL_EMBED_IDLE back to 300/120 (redeploy), or stop the apps if Modal is not used.

## 28 Dec: question log and privacy text

- Every answer stores messages.trace (jsonb): step times (from LangGraph task start/end events in graph.ask), models, rewritten search question, candidate count, shown/selected пункты, attempts. Older answers have no trace.
- Admin → Журнал вопросов (/admin/questions, filters all/slow/not_found/down; slow = SLOW_SECONDS, default 30): the asker is a pseudonym U-<md5(user id)[:6]>; "Показать автора" calls POST /admin/questions/{id}/reveal, which writes audit action user_revealed (audit_log CHECK widened in sql/app.sql). Failed questions (errors) are not saved and so not in the log yet.
- Privacy policy and terms (frontend/src/shared/i18n/ru-legal.ts) now say: open models on rented GPUs (Modal), no Google/OpenAI/OpenRouter; admins can view questions with the author as a pseudonym, reveals are audited; free for users. If the site goes back to Gemini, update that text.
- Quality page (Качество ответов) still shows the email of rated answers.

## Gotchas

- The rtk hook swallows output of piped or redirected ssh (and an scp into the scratchpad came out empty); write ssh output to a file under /private/tmp/claude-501 and cat it. To move a secret from the server into Vercel, use a small python `subprocess` script; never echo secrets.
- rtk rewrites grep and prints matches: use `/usr/bin/grep -c` on secret files.
- Do not run `python -m ingest.load md_files` on the server: document_versions is the source of truth now.
- Do not switch the server to open-models mode: publishing then embeds only `embedding_bge_m3`, and Gemini mode refuses to start until those пункты get Gemini vectors.
- Uzbek-titled acts (115 of 301) cannot be fetched by link: 0 of 23 sampled worked (10 of 10 Russian-titled did). Use Word upload for them.
- Gmail app password "customs-chatbot" (7 Dec) may serve the academy site: do not delete it. The server uses a new one.

## Uncommitted work (user commits)

- customs-rag-ui, branch admin-panel: chart colours and gridlines, cost hint, "Опубликован" column, clickable rows, repealed label, copied answer without double title (answer.ts + test). 75 tests pass. All of it is deployed.
- customs-rag: handoff files, research notes, eval runs.

## Open items

1. Rehearse live: Word upload of 8344992 (`research_notes/word-samples/8344992 (lex.uz Save in MS Word).doc`, Lex ID 8344992), then rollback.
2. Top up OpenRouter if interviewers will use it (about $0.008 per question).
3. Optional: real subdomain instead of sslip.io (A record to 35.168.92.96, new nginx server_name + certbot, update Vercel BACKEND_URL, redeploy).
4. Done 28 Dec: own repo kruzimatov/customs-rag with auto-deploy (see How to deploy).
5. Roadmap (not built): lex.uz update checker (needs per-language fetch and a title-insensitive compare), edition and entry-into-force dates on versions, bad answer -> reason -> test case loop, richer document page (пункты, version diff, citing answers), editor vs approver roles.

## Rules

Explain before each new file or function and wait for OK. No paid API calls without a cost estimate and a yes (tiny smoke tests under ~$0.05 inside an approved task are fine). Commit only when the user says, no AI attribution. Never touch the academy server (100.100.2.30) or the Virginia/Kitobon box. No em dashes. Update this file after each step.
