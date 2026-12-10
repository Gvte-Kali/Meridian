#!/usr/bin/bash
source "$(dirname -- "$0")/common.sh"
PGUSER=${PGUSER:-meridian_admin}
if [[ ! -v PG_ADMIN_PASSWORD ]]; then
    read -rs -p "Mot de passe PostgreSQL pour $PGUSER : " PG_ADMIN_PASSWORD
    printf '\n' >&2
fi
export PGUSER PG_ADMIN_PASSWORD
"${engine[@]}" run --rm --no-deps -T -e PGUSER -e PG_ADMIN_PASSWORD engine sh -ec '
    export ENGINE_DB_PASSWORD="$PGPASSWORD"
    export PGPASSWORD="$PG_ADMIN_PASSWORD"
    unset PG_ADMIN_PASSWORD
    exec python -m engine.migrate
'
