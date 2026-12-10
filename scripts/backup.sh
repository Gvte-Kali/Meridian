#!/usr/bin/bash
source "$(dirname -- "$0")/common.sh"
umask 077
mkdir -p backups
destination=$(mktemp -d "backups/$(date -u +%Y%m%dT%H%M%SZ).XXXXXX")
for database in meridian meridian_n8n; do
    docker exec meridian-db sh -ec '
        export PGPASSWORD="$POSTGRES_PASSWORD"
        exec pg_dump -Fc -U "$POSTGRES_USER" --dbname "$1"
    ' sh "$database" > "$destination/$database.partial"
    docker exec -i meridian-db pg_restore -l < "$destination/$database.partial" > /dev/null
    mv -- "$destination/$database.partial" "$destination/$database.dump"
done
printf '%s\n' "$destination"
