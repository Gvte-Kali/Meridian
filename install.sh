#!/usr/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if ! docker info >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  echo "Docker Engine et le plugin Compose sont requis. Vérifiez docker info et docker compose version." >&2
  exit 1
fi
docker compose config --quiet
# Dedicated directory for the unprivileged application user.
[[ ! -L backups && ! -L backups/auto ]] || { echo "Lien symbolique de sauvegarde refusé." >&2; exit 1; }
mkdir -p backups
install -d -m 0700 -o 10001 -g 10001 backups/auto
docker compose up --build --wait --wait-timeout 120 -d
docker compose exec -T app python -c 'from portfolio.app import templates; templates.env.get_template("index.html")'
docker compose port app 8000
if [[ "${1:-}" != --no-setup-display ]]; then
  docker compose exec -T app python -m portfolio.admin setup
fi
