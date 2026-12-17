#!/usr/bin/bash
# Meridian CLI managed v1
set -euo pipefail

usage() {
  printf '%s\n' "Usage : meridian {start|stop|restart|status|code|accounts|update|uninstall|users}" "         meridian user {add|passwd|rename|disable|enable|delete} IDENTIFIANT [NOUVEL_IDENTIFIANT]"
}
if [[ ${1:-} == user || ${1:-} == users ]]; then
  cd /opt/meridian-lite
  if [[ $1 == users ]]; then
    [[ $# -eq 1 ]] || { usage >&2; exit 2; }
    set -- list
  else
    shift
    case "${1:-}" in
      rename) [[ $# -eq 3 ]] || { usage >&2; exit 2; } ;;
      add|passwd|disable|enable|delete) [[ $# -eq 2 ]] || { usage >&2; exit 2; } ;;
      *) usage >&2; exit 2 ;;
    esac
  fi
  sudo -k
  sudo -v
  # A one-shot container can recover accounts even when the web service is stopped.
  exec sudo docker compose -p meridian-lite run --rm --no-deps app python -m portfolio.users "$@"
fi
if [[ $# -ne 1 ]]; then
  usage >&2
  exit 2
fi
case "$1" in
  code)
    if [[ ! -t 0 || ! -t 1 ]]; then
      echo "Le code confidentiel doit être consulté dans un terminal interactif." >&2
      exit 1
    fi
    cd /opt/meridian-lite
    # Invalider le ticket sudo pour demander une authentification selon la politique sudo locale.
    sudo -k
    printf '\n%s\n\n' "Code confidentiel d'initialisation — ne pas partager."
    sudo docker compose -p meridian-lite exec -T app python -m portfolio.admin setup
    ;;
  accounts)
    cd /opt/meridian-lite
    sudo docker compose -p meridian-lite exec -T app python -m portfolio.admin accounts
    ;;
  update)
    [[ $EUID -ne 0 ]] || { echo "Lancez meridian update sans sudo." >&2; exit 1; }
    cd /opt/meridian-lite
    [[ "$(git remote get-url origin)" == https://github.com/Gvte-Kali/Meridian.git ]] || { echo "Dépôt Meridian non reconnu." >&2; exit 1; }
    [[ "$(git branch --show-current)" == main ]] || { echo "La branche main est requise." >&2; exit 1; }
    [[ -z "$(git status --porcelain --untracked-files=no)" ]] || { echo "Modifications locales : mise à jour annulée." >&2; exit 1; }
    if [[ -L /usr/local/bin/meridian ]] || ! grep -Fxq '# Meridian CLI managed v1' /usr/local/bin/meridian; then
      echo "Exécutable CLI non reconnu ; mise à jour annulée." >&2
      exit 1
    fi
    sudo -k
    sudo -v
    printf '\n[1/4] Récupération des mises à jour\n'
    git pull --ff-only
    printf '\n[2/4] Reconstruction de Meridian (volume conservé)\n'
    sudo bash install.sh --no-setup-display
    printf '\n[3/4] Actualisation de la commande CLI\n'
    sudo install -m 0755 -o root -g root scripts/meridian-cli.sh /usr/local/bin/meridian.new
    sudo mv -T /usr/local/bin/meridian.new /usr/local/bin/meridian
    printf '\n[4/4] État du conteneur\n'
    exec /usr/local/bin/meridian status
    ;;
  uninstall)
    [[ -f /opt/meridian-lite/scripts/uninstall-linux.sh ]] || {
      echo "Désinstallateur introuvable. Mettez à jour le dépôt Meridian." >&2
      exit 1
    }
    exec bash /opt/meridian-lite/scripts/uninstall-linux.sh
    ;;
  start|stop|restart|status)
    cd /opt/meridian-lite
    case "$1" in
      start) sudo docker compose -p meridian-lite start app ;;
      stop) sudo docker compose -p meridian-lite stop app ;;
      restart) sudo docker compose -p meridian-lite restart app ;;
      status) sudo docker compose -p meridian-lite ps -a app ;;
    esac
    ;;
  *) usage >&2; exit 2 ;;
esac
