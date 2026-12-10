#!/usr/bin/bash
source "$(dirname -- "$0")/common.sh"
if [[ $# != 2 || ! -f $1 || ! $2 =~ ^meridian_restore_[a-z0-9_]{1,40}$ ]]; then
    echo 'Usage : scripts/restore.sh sauvegarde.dump meridian_restore_nom' >&2
    exit 2
fi
docker exec meridian-db sh -ec '
    export PGPASSWORD="$POSTGRES_PASSWORD"
    exec createdb -U "$POSTGRES_USER" --template=template0 -- "$1"
' sh "$2"
docker exec -i meridian-db sh -ec '
    export PGPASSWORD="$POSTGRES_PASSWORD"
    exec pg_restore --exit-on-error --single-transaction --no-owner --no-acl         -U "$POSTGRES_USER" --dbname "$1"
' sh "$2" < "$1"
