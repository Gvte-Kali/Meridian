#!/usr/bin/bash
# Installation serveur Linux. Exécuter avec le compte utilisateur habituel.
set -euo pipefail

target=/opt/meridian-lite
repository=https://github.com/Gvte-Kali/Meridian.git

if [[ $EUID -eq 0 ]]; then
  echo "Lancez ce script sans sudo ; sudo sera demandé pour les opérations nécessaires." >&2
  exit 1
fi

for cmd in git sudo docker; do
  command -v "$cmd" >/dev/null || { echo "Prérequis manquant : $cmd" >&2; exit 1; }
done
sudo docker info >/dev/null
sudo docker compose version >/dev/null

if [[ -L "$target" ]]; then
  echo "Refus : $target est un lien symbolique." >&2
  exit 1
fi

if [[ ! -e "$target" ]]; then
  sudo install -d -m 0755 -o "$(id -u)" -g "$(id -g)" "$target"
  git clone "$repository" "$target"
elif [[ ! -d "$target/.git" ]] || [[ "$(git -C "$target" remote get-url origin 2>/dev/null || true)" != "$repository" ]]; then
  echo "Refus : $target existe déjà et ne correspond pas au dépôt Meridian attendu." >&2
  exit 1
fi

cd "$target"
if [[ ! -w "$target" ]]; then
  echo "Le dossier $target doit être accessible en écriture à votre compte." >&2
  exit 1
fi

echo "Installation dans $target (aucune mise à jour automatique d'un dépôt existant)."
echo "Les volumes Docker existants seront conservés."

if [[ ! -e .env ]]; then
  umask 077
  read -r -p "Activer la configuration HTTPS Tailscale ? [o/N] : " answer
  case "$answer" in
    o|O|oui|Oui|OUI)
      read -r -p "Nom DNS complet de la machine Tailscale (sans https://) : " host
      if [[ ! "$host" =~ ^[a-zA-Z0-9][a-zA-Z0-9.-]*\.ts\.net$ ]]; then
        echo "Nom DNS invalide." >&2
        exit 1
      fi
      printf 'MERIDIAN_PORT=8090\nMERIDIAN_HOST=%s\nMERIDIAN_HTTPS=1\n' "$host" > .env
      ;;
    *) printf 'MERIDIAN_PORT=8090\nMERIDIAN_HTTPS=0\n' > .env ;;
  esac
fi

sudo bash "$target/install.sh"

# Fonction shell dédiée, compatible Bash et Zsh.
# Ne pas écraser les configurations existantes.
rcfile=""
case "${SHELL##*/}" in
  bash) rcfile="$HOME/.bashrc" ;;
  zsh) rcfile="${ZDOTDIR:-$HOME}/.zshrc" ;;
esac
if [[ -n "$rcfile" ]]; then
  if [[ ! -f "$rcfile" ]] || ! grep -Fq '# >>> Meridian CLI >>>' "$rcfile"; then
    printf '\n# >>> Meridian CLI >>>\nmeridian() { bash /opt/meridian-lite/scripts/meridian-cli.sh "$@"; }\n# <<< Meridian CLI <<<\n' >> "$rcfile"
  fi
  printf 'Rechargez votre terminal : source "%s"\n' "$rcfile"
else
  echo 'Shell non reconnu. Utilisez bash /opt/meridian-lite/scripts/meridian-cli.sh status.'
fi
echo "Commandes : meridian start | stop | restart | status"
echo "Pour HTTPS, configurez Tailscale Serve séparément selon la documentation."
