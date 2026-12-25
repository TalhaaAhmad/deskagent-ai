#!/bin/bash
# Runs on the server for every deployment. GitHub Actions sends it there, with IMAGE and DOMAIN.
# The new version starts beside the old one and only takes over once it is healthy.
# If anything fails before that, the old version simply goes on.
set -euo pipefail

: "${IMAGE:?}" "${DOMAIN:?}"
export HOME=${HOME:-/root} # Systems Manager can leave it out, and Docker needs it
HOME_DIR=${HOME_DIR:-/opt/viano-shield}
ACME_EMAIL=${ACME_EMAIL:-}
HTTP_PORT=${HTTP_PORT:-80} HTTPS_PORT=${HTTPS_PORT:-443} # only deploy/test.sh changes them
CADDY=caddy:2.11.9-alpine
NEW=viano-shield-$(date +%s)
SETTINGS=$HOME_DIR/env.$NEW # each version keeps its own, so a wrong setting can't break the version that runs

fail() { echo "FAILED: $1" >&2; exit 1; }

took_over=
clean_up() {
  [ -z "$took_over" ] || return 0
  docker rm -f "$NEW" > /dev/null 2>&1 || true
  rm -f "$SETTINGS"
  echo "The new version wasn't started. If there was an old one, it is still running." >&2
}
trap clean_up EXIT

# The first deployment can arrive while the server is still installing Docker.
for _ in $(seq 60); do docker info > /dev/null 2>&1 && break; sleep 5; done
docker info > /dev/null 2>&1 || fail "Docker isn't running on the server."

mkdir -p "$HOME_DIR/caddy"
cd "$HOME_DIR"
exec 9> deploy.lock
flock -w 600 9 || fail "Another deployment is still running."

# The settings, from AWS Systems Manager. Never printed.
if [ -z "${SKIP_AWS:-}" ]; then
  REGION=$(cut -d. -f4 <<< "${IMAGE%%/*}")
  (umask 077; aws ssm get-parameter --region "$REGION" --name /viano-shield/env --with-decryption \
    --query Parameter.Value --output text > "$SETTINGS") || fail "Can't read /viano-shield/env in AWS Parameter Store."
  aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "${IMAGE%%/*}" > /dev/null 2>&1 || fail "The server may not read the images."
  docker pull -q "$IMAGE" > /dev/null || fail "Can't download $IMAGE."
else
  (umask 077; cp env.test "$SETTINGS") # only deploy/test.sh does this
fi
chown 10001 "$SETTINGS" && chmod 400 "$SETTINGS" # the app's own user, see backend/Dockerfile
if grep -qE '^DATABASE_URL=.*@(localhost|127\.0\.0\.1)' "$SETTINGS"; then
  fail "DATABASE_URL in /viano-shield/env is the database on your own computer."
fi

run=(-v "$SETTINGS:/app/.env:ro" --log-opt max-size=10m --log-opt max-file=3)

echo "Updating the database"
docker run --rm "${run[@]}" "$IMAGE" alembic upgrade head
docker run --rm "${run[@]}" "$IMAGE" python -m app.db.seed

echo "Starting the new version"
docker network inspect viano-shield > /dev/null 2>&1 || docker network create viano-shield > /dev/null
docker run -d --name "$NEW" --label app=viano-shield --restart unless-stopped "${run[@]}" "$IMAGE" > /dev/null
for _ in $(seq 45); do
  health=$(docker inspect -f '{{.State.Health.Status}}' "$NEW")
  [ "$health" = healthy ] && break
  sleep 2
done
if [ "$health" != healthy ]; then
  docker logs --tail 40 "$NEW" >&2 || true
  fail "The new version didn't start."
fi
docker network connect --alias api viano-shield "$NEW" # from now on Caddy finds it
took_over=yes

# Caddy answers on https and gets its own certificate. It finds the app by the name "api".
{
  [ -z "$ACME_EMAIL" ] || printf '{\n\temail %s\n}\n' "$ACME_EMAIL"
  cat << CADDYFILE
$DOMAIN {
	reverse_proxy {
		dynamic a api 8000 {
			refresh 1s
		}
		lb_try_duration 15s
		flush_interval -1
	}
}
CADDYFILE
} > caddy/Caddyfile
if [ "$(docker inspect -f '{{.Config.Image}} {{.State.Running}}' caddy 2> /dev/null)" = "$CADDY true" ]; then
  docker exec caddy caddy reload --config /etc/caddy/Caddyfile > /dev/null 2>&1 || fail "Caddy refused its settings."
else
  docker rm -f caddy > /dev/null 2>&1 || true
  docker run -d --name caddy --network viano-shield --restart unless-stopped -p "$HTTP_PORT:80" -p "$HTTPS_PORT:443" \
    -v "$HOME_DIR/caddy:/etc/caddy:ro" -v caddy_data:/data --log-opt max-size=10m --log-opt max-file=3 "$CADDY" > /dev/null || {
    echo "Who uses port $HTTP_PORT or $HTTPS_PORT:" >&2
    ss -tanp "sport = :$HTTP_PORT or sport = :$HTTPS_PORT" >&2 || true
    fail "Caddy didn't start."
  }
fi
sleep 3

# Old versions may first finish the answers they are writing.
for old in $(docker ps -aq --filter label=app=viano-shield); do
  [ "$(docker inspect -f '{{.Name}}' "$old")" = "/$NEW" ] && continue
  docker stop -t 65 "$old" > /dev/null
  docker rm "$old" > /dev/null
done
find "$HOME_DIR" -maxdepth 1 -name "env.viano-shield-*" ! -path "$SETTINGS" -delete
docker image prune -af > /dev/null
echo "DONE: $IMAGE is running"
