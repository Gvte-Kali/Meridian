#!/usr/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if ! docker info >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  echo "Docker Engine et le plugin Compose sont requis. Vérifiez docker info et docker compose version." >&2
  exit 1
fi
arch=$(docker info --format '{{.Architecture}}')
case "$arch" in
  x86_64|amd64|arm64|aarch64) printf 'Architecture Docker · %s\n' "$arch" ;;
  *) echo "Architecture Docker non prise en charge : $arch" >&2; exit 1 ;;
esac
docker compose config --quiet
existing=$(docker compose ps -aq app)
if [[ -n "$existing" ]]; then
  echo "Installation détectée. Les volumes existants seront conservés."
else
  echo "Préparation du conteneur Meridian."
fi
# Dedicated directory for the unprivileged application user.
[[ ! -L backups && ! -L backups/auto ]] || { echo "Lien symbolique de sauvegarde refusé." >&2; exit 1; }
mkdir -p backups
install -d -m 0700 -o 10001 -g 10001 backups/auto
docker compose up --build --wait --wait-timeout 120 -d
docker compose exec -T app python -c 'from portfolio.app import templates; templates.env.get_template("index.html")'
binding=$(docker compose port app 8000)
printf 'Accès sur cet hôte · http://%s\n' "$binding"
echo "Installation avec CLI : meridian url pour Tailscale Serve, meridian update pour les mises à jour."
echo "Installation manuelle : sauvegarder, puis git pull --ff-only et relancer cet installateur."
if [[ "${1:-}" != --no-setup-display ]]; then
  docker compose exec -T app python -m portfolio.admin setup
fi
