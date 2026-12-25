#!/bin/bash
# GitHub Actions runs this: it sends server.sh to the server, waits, and shows what happened.
# Needs AWS permissions, and IMAGE, DOMAIN and INSTANCE_ID. ACME_EMAIL is optional.
set -euo pipefail

: "${IMAGE:?}" "${DOMAIN:?}" "${INSTANCE_ID:?}"
[[ $DOMAIN =~ ^[a-z0-9.-]+$ ]] || { echo "BACKEND_DOMAIN must be only a name, such as my-app.duckdns.org"; exit 1; }
[[ ${ACME_EMAIL:-} =~ ^[^[:space:]\'\"]*$ ]] || { echo "ACME_EMAIL isn't an email address"; exit 1; }

script=$(base64 -w0 "$(dirname "$0")/server.sh")
command="echo $script | base64 -d > /tmp/deploy.sh && IMAGE='$IMAGE' DOMAIN='$DOMAIN' ACME_EMAIL='${ACME_EMAIL:-}' bash /tmp/deploy.sh"
id=$(aws ssm send-command --instance-ids "$INSTANCE_ID" --document-name AWS-RunShellScript \
  --comment "Deploy the Viano Shield API backend" --parameters "$(jq -n --arg c "$command" '{commands: [$c], executionTimeout: ["900"]}')" \
  --query Command.CommandId --output text)

state=Pending
for _ in $(seq 180); do
  sleep 5
  # Right after sending, AWS may not know the command yet.
  state=$(aws ssm get-command-invocation --command-id "$id" --instance-id "$INSTANCE_ID" --query Status --output text 2> /dev/null || echo Pending)
  case $state in Pending | InProgress | Delayed) ;; *) break ;; esac
done
aws ssm get-command-invocation --command-id "$id" --instance-id "$INSTANCE_ID" \
  --query '[StandardOutputContent, StandardErrorContent]' --output text
[ "$state" = Success ] || { echo "The deployment ended with: $state"; exit 1; }

echo "Waiting for https://$DOMAIN"
for _ in $(seq 36); do
  if curl -fsS -m 10 "https://$DOMAIN/api/health"; then echo; exit 0; fi
  sleep 5
done
echo "The server runs, but https://$DOMAIN doesn't answer. Does the name point to the server's address?"
exit 1
