#!/usr/bin/bash
# Installation serveur Linux depuis un compte non root.
set -euo pipefail

target=/opt/meridian-lite
repository=https://github.com/Gvte-Kali/Meridian.git
blue='' amber='' red='' reset=''
if [[ -t 1 && "${TERM:-dumb}" != dumb && -z "${NO_COLOR+x}" ]]; then
  blue=$'\033[1;34m'
  amber=$'\033[1;33m'
  red=$'\033[1;31m'
  reset=$'\033[0m'
fi
section() { printf '\n%s%s%s\n\n' "$blue" "$1" "$reset"; }
ok() { printf '%s[OK]%s %s\n' "$blue" "$reset" "$1"; }
warn() { printf '%s[ATTENTION]%s %s\n' "$amber" "$reset" "$1" >&2; }
fail() { printf '%s[ERREUR]%s %s\n' "$red" "$reset" "$1" >&2; exit 1; }

section "========== MERIDIAN — Installation Linux =========="
[[ $EUID -ne 0 ]] || fail "Lancez sans sudo."
[[ -t 0 ]] || fail "Un terminal interactif est requis."
section "01 — Prérequis"
command -v sudo >/dev/null || fail "sudo est requis."
sudo -v
[[ ! -f /run/reboot-required ]] || fail "Redémarrage requis. Redémarrez manuellement avant installation."

install_prerequisites() {
  local need_docker=0 arch codename pkg tmp
  if ! command -v docker >/dev/null || ! sudo docker compose version >/dev/null 2>&1; then
    need_docker=1
  fi
  if [[ "$need_docker" == 0 ]] && command -v git >/dev/null; then
    return
  fi
  if [[ ! -r /etc/os-release ]] || ! command -v apt-get >/dev/null; then
    fail "Installation automatique disponible sur Debian/Raspberry Pi OS 64 bits."
  fi
  (
    . /etc/os-release
    [[ "${ID:-}" == debian || "${ID:-}" == raspbian ]] &&
      [[ "${VERSION_CODENAME:-}" == trixie || "${VERSION_CODENAME:-}" == bookworm ]]
  ) || fail "Distribution non prise en charge par l'installation automatique."
  arch=$(dpkg --print-architecture)
  case "$arch" in arm64|amd64) ;; *) fail "Architecture non prise en charge : $arch" ;; esac
  codename=$( . /etc/os-release; printf '%s' "$VERSION_CODENAME" )
  sudo apt-get update
  sudo apt-get install -y ca-certificates curl git
  [[ "$need_docker" == 1 ]] || return 0
  for pkg in docker.io docker-compose docker-compose-v2 docker-doc docker-buildx podman-docker containerd runc; do
    if [[ "$(dpkg-query -W -f='${db:Status-Status}' "$pkg" 2>/dev/null || true)" == installed ]]; then
      fail "Paquet potentiellement incompatible : $pkg. Aucun paquet supprimé."
    fi
  done
  if ! grep -qs 'download.docker.com/linux/debian' /etc/apt/sources.list /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/*.sources; then
    [[ ! -e /etc/apt/sources.list.d/docker.sources ]] || fail "docker.sources existe déjà avec une autre configuration."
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

section "02 — Docker et Compose"
install_prerequisites
sudo docker info >/dev/null || fail "Docker ne répond pas. Vérifiez sudo systemctl status docker."
sudo docker compose version
ok "Docker et Compose disponibles."

section "03 — Mémoire et swap"
free -h
swapon --show
limits=$(sudo docker info --format '{{.MemoryLimit}} {{.SwapLimit}}') || fail "Vérification Docker impossible."
if [[ "$limits" != "true true" ]]; then
  warn "Limites mémoire/swap indisponibles : $limits."
  printf '%s\n' "Consultez https://gvte-kali.github.io/Meridian/installation/ (cgroups)."
  fail "Corrigez la configuration puis redémarrez manuellement avant de relancer."
fi
ok "Contrôleurs mémoire et swap disponibles."
if [[ $(awk '/^SwapTotal:/ {print $2}' /proc/meminfo) == 0 ]]; then
  warn "Aucun swap actif. Prévoir une réserve adaptée sur un Pi de 1 Go."
fi
[[ ! -f /run/reboot-required ]] || fail "Redémarrez manuellement avant de poursuivre."

section "04 — Préparation du dossier"
[[ ! -L "$target" ]] || fail "$target est un lien symbolique."
if [[ ! -e "$target" ]]; then
  sudo install -d -m 0755 -o "$(id -u)" -g "$(id -g)" "$target"
  git clone "$repository" "$target"
elif [[ ! -d "$target/.git" ]] || [[ "$(git -C "$target" remote get-url origin 2>/dev/null || true)" != "$repository" ]]; then
  fail "$target existe déjà et ne correspond pas au dépôt attendu."
fi
cd "$target"
[[ -w "$target" ]] || fail "$target doit être accessible en écriture."
ok "Dossier : $target. Aucun volume existant supprimé."

section "05 — Configuration HTTPS"
if [[ ! -e .env ]]; then
  umask 077
  while true; do
    printf '\nActiver HTTPS via Tailscale ?\nFormat : o (oui) ou n (non). Entrée = n.\n'
    read -e -r -p "Votre choix [o/N] : " answer || fail "Saisie interrompue."
    case "${answer,,}" in
      o|oui)
        while true; do
          printf '\nFormat attendu : nom-machine.nom-tailnet.ts.net\nExemple : meridian.exemple.ts.net\nSans https://, port ni barre finale.\n'
          read -e -r -p "Nom DNS : " host || fail "Saisie interrompue."
          host="${host,,}"
          if [[ "$host" =~ ^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.){2}ts\.net$ ]]; then
            break
          fi
          warn "Nom DNS invalide. Réessayez (Ctrl+C pour quitter)."
        done
        printf 'MERIDIAN_PORT=8090\nMERIDIAN_HOST=%s\nMERIDIAN_HTTPS=1\n' "$host" > .env
        break ;;
      ''|n|non)
        printf 'MERIDIAN_PORT=8090\nMERIDIAN_HTTPS=0\n' > .env
        break ;;
      *) warn "Réponse invalide : saisir o ou n." ;;
    esac
  done
  ok "Configuration enregistrée."
else
  ok "Configuration .env existante conservée."
fi

section "06 — Construction et démarrage du conteneur"
sudo bash "$target/install.sh"
ok "Conteneur démarré et vérification de santé réussie."

section "07 — Raccourci CLI"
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
  warn "Shell non reconnu. Utilisez bash /opt/meridian-lite/scripts/meridian-cli.sh status."
fi
section "Installation terminée"
printf '%s\n' "Commandes : meridian start | stop | restart | status" "Pour HTTPS, configurez Tailscale Serve séparément selon la documentation."
