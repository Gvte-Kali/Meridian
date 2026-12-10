#!/usr/bin/bash
source "$(dirname -- "$0")/common.sh"
umask 077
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
if [[ ! -e .env ]]; then
    (
        set -o noclobber
        while IFS= read -r line; do
            case "$line" in
                POSTGRES_PASSWORD=|N8N_DB_PASSWORD=|N8N_ENCRYPTION_KEY=|ENGINE_DB_PASSWORD=|ENGINE_API_TOKEN=)
                    printf '%s%s\n' "$line" "$(openssl rand -hex 32)" ;;
                *) printf '%s\n' "$line" ;;
            esac
        done < .env.example > .env
    )
fi
case "$1" in
    --fresh) "${base[@]}" up -d --wait ;;
esac
mkdir -p -m 755 private/imports
"${engine[@]}" build engine
scripts/migrate.sh
"${engine[@]}" up -d --wait engine
