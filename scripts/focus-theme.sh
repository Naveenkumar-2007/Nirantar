#!/bin/sh
# Run only inside the local development Keycloak container.
set -eu
umask 077
cfg=$(mktemp)
trap 'rm -f "$cfg"' EXIT
admin() { /opt/keycloak/bin/kcadm.sh "$@" --config "$cfg"; }
admin config credentials --server http://localhost:8080 --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null
admin get clients -r nirantar -q clientId=nirantar-dashboard --fields clientId,redirectUris,webOrigins
admin get realms/nirantar --fields loginTheme
admin update realms/nirantar -s loginTheme=nirantar -n
admin get realms/nirantar --fields loginTheme
