#!/usr/bin/bash
# Installation serveur Linux. Exécuter avec le compte utilisateur habituel.
set -euo pipefail

target=/opt/meridian-lite
repository=https://github.com/Gvte-Kali/Meridian.git

if [[ $EUID -eq 0 ]]; then
  echo "Lancez ce script sans sudo ; sudo sera demandé pour les opérations nécessaires." >&2
  exit 1
fi

# Préserver tout moteur Docker fonctionnel. Ne jamais purger les paquets existants.
command -v sudo >/dev/null || { echo "sudo est requis." >&2; exit 1; }
sudo -v

install_prerequisites() {
  local need_docker=0 arch codename pkg tmp
  if ! command -v docker >/dev/null || ! sudo docker compose version >/dev/null 2>&1; then
    need_docker=1
  fi
  if [[ "$need_docker" == 0 ]] && command -v git >/dev/null; then
    return
  fi
  if [[ ! -r /etc/os-release ]] || ! command -v apt-get >/dev/null; then
    echo "Installation automatique disponible sur Debian/Raspberry Pi OS 64 bits. Consultez la documentation." >&2
    return 1
  fi
  (
    . /etc/os-release
    [[ "${ID:-}" == debian || "${ID:-}" == raspbian ]] &&
      [[ "${VERSION_CODENAME:-}" == trixie || "${VERSION_CODENAME:-}" == bookworm ]]
  ) || { echo "Distribution non prise en charge par l'installation automatique." >&2; return 1; }
  arch=$(dpkg --print-architecture)
  case "$arch" in arm64|amd64) ;; *) echo "Architecture non prise en charge : $arch" >&2; return 1 ;; esac
  codename=$( . /etc/os-release; printf '%s' "$VERSION_CODENAME" )

  sudo apt-get update
  sudo apt-get install -y ca-certificates curl git
  [[ "$need_docker" == 1 ]] || return 0

  for pkg in docker.io docker-compose docker-compose-v2 docker-doc docker-buildx podman-docker containerd runc; do
    if [[ "$(dpkg-query -W -f='${db:Status-Status}' "$pkg" 2>/dev/null || true)" == installed ]]; then
      echo "Paquet potentiellement incompatible : $pkg. Aucun paquet ne sera supprimé automatiquement." >&2
      return 1
    fi
  done

  # Réutiliser un dépôt Docker existant, sans écraser sa configuration.
  if ! grep -qs 'download.docker.com/linux/debian' /etc/apt/sources.list /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/*.sources; then
    if [[ -e /etc/apt/sources.list.d/docker.sources ]]; then
      echo "Le fichier docker.sources existe déjà avec une autre configuration ; arrêt." >&2
      return 1
    fi
    sudo install -d -m 0755 /etc/apt/keyrings
    if [[ ! -e /etc/apt/keyrings/docker.asc ]]; then
      tmp=$(mktemp)
      if ! curl -fsSL https://download.docker.com/linux/debian/gpg -o "$tmp"; then
        rm -f "$tmp"
        return 1
      fi
      sudo install -m 0644 "$tmp" /etc/apt/keyrings/docker.asc
      rm -f "$tmp"
    fi
    printf 'Types: deb\nURIs: https://download.docker.com/linux/debian\nSuites: %s\nComponents: stable\nArchitectures: %s\nSigned-By: /etc/apt/keyrings/docker.asc\n' "$codename" "$arch" |
      sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null
  fi
  sudo apt-get update
  sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  sudo systemctl enable --now containerd docker
}

install_prerequisites
if ! sudo docker info >/dev/null; then
  echo "Docker est installé mais ne répond pas. Vérifiez sudo systemctl status docker." >&2
  exit 1
fi
sudo docker compose version
if [[ -f /run/reboot-required ]]; then
  echo "Le système signale un redémarrage nécessaire. Aucun redémarrage automatique dans cette version."
  echo "Redémarrez puis relancez cet installateur ; Docker déjà installé sera conservé." >&2
  exit 1
fi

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
