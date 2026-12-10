#!/usr/bin/bash
source "$(dirname -- "$0")/common.sh"
umask 077
for program in docker git flock; do
    command -v "$program" >/dev/null || { echo "Prérequis absent : $program" >&2; exit 1; }
done
case "$(uname -m)" in x86_64|aarch64|arm64) ;; *) echo "Architecture non prise en charge." >&2; exit 1 ;; esac
docker info >/dev/null
docker compose version >/dev/null
available=$(df -Pk . | awk 'END {print $4}')
minimum=524288
if [[ ${1:-} == --fresh ]]; then minimum=4194304; fi
if (( available < minimum )); then
    echo "Espace libre insuffisant dans le checkout. Vérifiez également le stockage du démon Docker." >&2
    exit 1
fi
# Serialize setup of local configuration and Compose operations.
mkdir -p private
exec 9>private/install.lock
flock -x 9
case "${1:-}" in
    --engine-only) ;;
    --fresh)
        if [[ ! -f private/fresh-instance ]]; then
            networks=$(docker network ls --format '{{.Name}}')
            volumes=$(docker volume ls --format '{{.Name}}')
            containers=$(docker ps -a --format '{{.Names}}')
            if grep -qx meridian_net <<< "$networks" ||
                grep -Eq '^meridian_(postgres|n8n)_data$' <<< "$volumes" ||
                grep -Eq '^meridian-(db|n8n)$' <<< "$containers"; then
                echo 'Installation existante détectée. Suivre docs/MIGRATION.md.' >&2
                exit 1
            fi
            mkdir -p private
            touch private/fresh-instance
        fi
        ;;
    *)
        echo 'Usage : scripts/install.sh --fresh|--engine-only' >&2
        exit 2
        ;;
esac
docker run --rm --user "$(id -u):$(id -g)" \
    --mount "type=bind,source=$PWD,target=/checkout" \
    python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c \
    python /checkout/engine/bootstrap.py --profile "${MERIDIAN_PROFILE:-server}"
case "$1" in
    --fresh) "${base[@]}" up -d --wait ;;
esac
mkdir -p -m 755 private/imports
"${engine[@]}" build engine web
if [[ $1 == --fresh && ! -v PG_ADMIN_PASSWORD ]]; then
    PG_ADMIN_PASSWORD=$("${base[@]}" exec -T db printenv POSTGRES_PASSWORD)
    PGUSER=$("${base[@]}" exec -T db printenv POSTGRES_USER)
    export PG_ADMIN_PASSWORD PGUSER
fi
scripts/migrate.sh
unset PG_ADMIN_PASSWORD
"${engine[@]}" up -d --wait engine web
printf 'Meridian Web : http://%s\n' "$("${engine[@]}" port web 8000)"
printf 'Premier compte : affichez le code local avec ./scripts/setup-code.sh\n'
printf 'Pour configurer n8n et Google Sheets : docs/USER_GUIDE.md\n'
