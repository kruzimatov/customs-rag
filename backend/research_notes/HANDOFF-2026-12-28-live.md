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

## How to deploy a change (nothing is on GitHub)

Origin of both repos is the academy GitHub; nothing was pushed (permission to reuse not confirmed). Deploy from the Mac.

Backend:
```
cd ~/Desktop/Projects/customs-rag
git archive admin-panel app ingest sql requirements.txt | gzip > /tmp/backend.tgz
scp -i ~/Downloads/kitobon_pem_login.pem /tmp/backend.tgz ubuntu@35.168.92.96:/tmp/
ssh ... 'cd /var/www/customs-rag && sh backup.sh && rm -rf app.prev && mv app app.prev && mkdir app && tar xzf /tmp/backend.tgz -C app && echo <commit> > app/REVISION && venv/bin/pip install -q -r app/requirements.txt && PGPASSWORD=$(cat .db-password) psql -h 127.0.0.1 -U customs_rag -d customs_rag -q -f app/sql/app.sql && sudo systemctl restart customs-rag'
```
Run `sql/app.sql` before the new code starts (it is idempotent). Rollback: swap app.prev back and restart.

Frontend (deploys local files, including uncommitted ones):
```
rsync -a --delete --exclude node_modules --exclude .vercel --exclude dist ~/Desktop/Projects/customs-rag-ui/ <copy dir>/
cd <copy dir> && vercel link --yes --project customs-rag-demo && vercel deploy --prod --yes
```
Do not deploy from customs-rag-ui itself: its `.vercel` links the old `customs-rag-ui` project. Vercel env (production): BACKEND_URL, PROXY_SECRET (= server .env), VITE_SEAL_PUBLIC_KEY (= /var/www/customs-rag/seal-public-key.txt).

## Gotchas

- The rtk hook swallows output of piped or redirected ssh (and an scp into the scratchpad came out empty). To move a secret from the server into Vercel, use a small python `subprocess` script; never echo secrets.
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
4. Optional: user's own GitHub repos, then `git pull` on the server and Vercel auto-deploy.
5. Roadmap (not built): lex.uz update checker (needs per-language fetch and a title-insensitive compare), edition and entry-into-force dates on versions, bad answer -> reason -> test case loop, richer document page (пункты, version diff, citing answers), editor vs approver roles.

## Rules

Explain before each new file or function and wait for OK. No paid API calls without a cost estimate and a yes (tiny smoke tests under ~$0.05 inside an approved task are fine). Commit only when the user says, no AI attribution. Never touch the academy server (100.100.2.30) or the Virginia/Kitobon box. No em dashes. Update this file after each step.
