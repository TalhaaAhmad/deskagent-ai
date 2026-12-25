#!/bin/bash
# Tries server.sh for real, on GitHub's computer and without AWS: a first deployment, an update
# while a customer is writing, and a broken version. Needs the image deskagent:test and an empty Postgres.
# Don't run it on your own computer: it removes Docker images that nothing uses.
set -euo pipefail

[ "${SUDO_USER:-}" = runner ] || { echo "Only for GitHub Actions"; exit 1; }
export HOME_DIR=/tmp/viano-shield IMAGE=deskagent:test DOMAIN=localhost SKIP_AWS=yes
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$HOME_DIR"
# On GitHub's computer, 443 is sometimes taken. Linux uses ports from 32768 for outgoing connections, so stay below.
free_port() { local port=$1; while [ -n "$(ss -Htan "sport = :$port")" ]; do port=$((port + 1)); done; echo "$port"; }
HTTP_PORT=$(free_port 18080) HTTPS_PORT=$(free_port 18443)
export HTTP_PORT HTTPS_PORT
site=https://localhost:$HTTPS_PORT
step() { echo; echo "=== $1"; }
ask() { curl -kfsS -m 20 "$@"; } # -k: for localhost, Caddy signs the certificate itself
running() { docker ps -q --filter label=app=viano-shield; }

cat > "$HOME_DIR/env.test" << 'ENV'
AI_MODE=mock
DATABASE_URL=postgresql+psycopg://postgres@172.17.0.1:5432/postgres
DATABASE_PASSWORD='test'
SESSION_SECRET=only-for-the-tests-on-github-actions
ENV

step "The first deployment"
bash "$here/server.sh"
for _ in $(seq 20); do ask "$site/api/health" > /dev/null 2>&1 && break; sleep 1; done
ask "$site/api/health" | grep '"ok"'
first=$(running)
[ "$(wc -w <<< "$first")" = 1 ]

step "No secrets in the image, and not the root user"
docker run --rm --entrypoint sh "$IMAGE" -c 'test ! -e /app/.env && test "$(id -u)" = 10001'

step "The owner's cookie is only sent over https"
docker exec "$first" python -c "
from sqlalchemy.orm import Session
from app.db.connection import engine
from app.services import accounts
with Session(engine) as db: accounts.save_account(db, 'Test', 'owner@example.com', 'a-made-up-password')"
ask -D - -o /dev/null -H 'Content-Type: application/json' \
  -d '{"email": "owner@example.com", "password": "a-made-up-password"}' "$site/api/auth/login" | grep -i '^set-cookie:.*secure'

step "A chat answers line by line through Caddy"
chat=$(ask -H 'Content-Type: application/json' -d '{}' "$site/api/conversations")
answer=$(ask -H "X-Chat-Token: $(jq -r .token <<< "$chat")" -H 'Content-Type: application/json' \
  -d '{"client_message_id": "first-message", "text": "AC service karwani hai"}' \
  "$site/api/conversations/$(jq -r .id <<< "$chat")/messages/live")
echo "$answer"
[[ $answer == *'"step"'*'"reply"'* ]]

step "An update, while somebody asks all the time"
(while [ ! -e "$HOME_DIR/stop" ]; do ask "$site/api/catalogue" > /dev/null || echo failed >> "$HOME_DIR/failures"; sleep 0.1; done) &
bash "$here/server.sh"
touch "$HOME_DIR/stop"; wait
[ ! -e "$HOME_DIR/failures" ] || { echo "Requests failed during the update: $(wc -l < "$HOME_DIR/failures")"; exit 1; }
second=$(running)
[ "$(wc -w <<< "$second")" = 1 ] && [ "$first" != "$second" ]

step "A broken version never takes over"
sed -i 's/^SESSION_SECRET=.*/SESSION_SECRET=short/' "$HOME_DIR/env.test"
if bash "$here/server.sh"; then echo "It should have failed"; exit 1; fi
[ "$(running)" = "$second" ]
ask "$site/api/health" | grep '"ok"'

step "The working version comes back after a restart"
docker restart "$second" caddy > /dev/null
for _ in $(seq 30); do ask "$site/api/health" > /dev/null 2>&1 && break; sleep 1; done
ask "$site/api/health" | grep '"ok"'
echo; echo "Everything works"
