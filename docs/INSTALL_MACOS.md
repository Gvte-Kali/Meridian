# Installation macOS et procédure Compose universelle

Cible à valider : Docker Desktop en mode conteneurs Linux, sur Mac Intel ou Apple Silicon. Docker choisit la plateforme native. Éviter de forcer `linux/amd64` sur Apple Silicon. La procédure manuelle ci-dessous utilise le shell POSIX de macOS sans dépendre de `/usr/bin/bash` sur l’hôte.

Dans un **Docker neuf pour Meridian**, après clonage :

```sh
docker info --format '{{.OSType}}/{{.Architecture}}'
docker compose version
docker ps -a --filter name=meridian-
docker network ls --filter name=meridian_net
docker volume ls --filter name=meridian_
```

Si des ressources Meridian existent déjà, suivre la [migration](MIGRATION.md). Sinon :

```sh
docker run --rm --mount "type=bind,source=$PWD,target=/checkout" \
  python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c \
  python /checkout/engine/bootstrap.py --profile desktop
mkdir -p private/imports
docker compose up -d --wait
docker compose -f compose.engine.yaml build
PGUSER=$(docker compose exec -T db printenv POSTGRES_USER) \
PG_ADMIN_PASSWORD=$(docker compose exec -T db printenv POSTGRES_PASSWORD) \
docker compose -f compose.engine.yaml run --rm --no-deps -T -e PGUSER -e PG_ADMIN_PASSWORD engine sh -ec \
  'export ENGINE_DB_PASSWORD="$PGPASSWORD"; export PGPASSWORD="$PG_ADMIN_PASSWORD"; unset PG_ADMIN_PASSWORD; exec python -m engine.migrate'
docker compose -f compose.engine.yaml up -d --wait
docker compose -f compose.engine.yaml exec engine printenv WEB_SETUP_CODE
```

Sur Mac, limiter l’accès au checkout et aux secrets à l’utilisateur local. L’éditeur Web écoute par défaut sur `localhost:8088`. Pour lancer n8n, créer le compte propriétaire et importer les [workflows](AUTOMATION.md) dans l’éditeur.
