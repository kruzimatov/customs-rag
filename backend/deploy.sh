#!/bin/sh
# Server deploy of origin/main: DB backup, check out, install, apply sql/app.sql, restart, health check.
# If the API does not come up, the previous commit goes back. GitHub Actions runs this through a
# forced-command SSH key on every push that changes backend/; by hand: sh /var/www/customs-rag/repo/backend/deploy.sh
# The body sits in main() so the shell has read all of it before a checkout rewrites this file.
ROOT=/var/www/customs-rag

release() {
  git -C "$ROOT/repo" checkout -q --detach "$1" &&
    "$ROOT/venv/bin/pip" install -q -r "$ROOT/app/requirements.txt" &&
    PGPASSWORD=$(cat "$ROOT/.db-password") PGOPTIONS="-c client_min_messages=warning" psql -h 127.0.0.1 -U customs_rag -d customs_rag -q -v ON_ERROR_STOP=1 \
      -f "$ROOT/app/sql/app.sql" &&
    sudo systemctl restart customs-rag &&
    healthy
}

healthy() {
  for _ in $(seq 30); do
    sleep 2
    curl -fs http://127.0.0.1:8760/health >/dev/null && return 0
  done
  journalctl -u customs-rag -n 20 --no-pager
  return 1
}

main() {
  set -eu
  cd "$ROOT"
  exec 9>.deploy.lock
  flock -n 9 || { echo "another deploy is running"; exit 1; }
  sh backup.sh
  prev=$(git -C repo rev-parse HEAD)
  git -C repo fetch -q origin main
  new=$(git -C repo rev-parse origin/main)
  echo "deploying $new (was $prev)"
  if release "$new"; then
    echo "$new" >REVISION
    echo "deployed $new"
    exit 0
  fi
  echo "deploy of $new failed, going back to $prev"
  release "$prev" && echo "back on $prev"
  exit 1
}

main "$@"
exit
