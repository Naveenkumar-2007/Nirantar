#!/bin/bash
set -euo pipefail
cd /opt/nirantar/deploy
umask 077
if ! test -e .env; then
  if docker volume inspect nirantar-pilot_pgdata >/dev/null 2>&1; then
    echo 'Missing pilot secrets for existing database' >&2
    exit 1
  fi
  tmp=$(mktemp)
  {
    echo NIRANTAR_VERSION=pilot
    echo NIRANTAR_DOMAIN=pilot.invalid
    echo NIRANTAR_API_DOMAIN=api.pilot.invalid
    echo ACME_EMAIL=admin@pilot.invalid
    for key in OWNER_DB_PASSWORD APP_DB_PASSWORD KEYCLOAK_DB_PASSWORD S3_ACCESS_KEY S3_SECRET_KEY KEYCLOAK_ADMIN_PASSWORD NIRANTAR_DASHBOARD_CLIENT_SECRET API_KEY_PEPPER APPROVAL_SIGNING_KEY PLATFORM_ADMIN_KEY; do
      printf '%s=%s\n' "$key" "$(openssl rand -hex 32)"
    done
    printf 'NIRANTAR_SESSION_SECRET=%s\n' "$(openssl rand -base64 32 | tr '+/' '-_' | tr -d '=')"
    printf 'DATA_KEYS=pilot:%s\n' "$(openssl rand -base64 32)"
  } > "$tmp"
  mv "$tmp" .env
fi
compose=(docker compose --env-file .env -f compose.prod.yml -f aws/compose.private.yml)
"${compose[@]}" config --quiet
"${compose[@]}" up -d --no-build postgres redis keycloak backup
if [[ ${1:-} == --infra ]]; then exit 0; fi
"${compose[@]}" up -d --no-build api web
"${compose[@]}" ps --format '{{.Service}} {{.Status}}'
