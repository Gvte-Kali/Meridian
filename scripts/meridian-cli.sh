#!/usr/bin/bash
# Meridian CLI managed v1
set -euo pipefail

# Clear only interactive terminals; preserve redirected output and automation.
if [[ -t 0 && -t 1 && -n ${TERM:-} && ${TERM:-} != dumb && ${MERIDIAN_KEEP_SCREEN:-0} != 1 ]]; then
  clear -x 2>/dev/null || printf '\033[H\033[2J'
fi

cyan= blue= gold= orange= purple= gray= reset=
if [[ -t 1 && -z ${NO_COLOR+x} && ${TERM:-} != dumb ]]; then
  cyan=$'\e[1;96m' blue=$'\e[1;94m' gold=$'\e[93m'
  orange=$'\e[38;5;215m' purple=$'\e[95m' gray=$'\e[90m' reset=$'\e[0m'
fi

section() {
  local width=${COLUMNS:-} line
  if [[ ! $width =~ ^[1-9][0-9]{0,3}$ ]]; then
    width=$(tput cols 2>/dev/null || echo 72)
  fi
  (( width > 72 )) && width=72
  (( width < 5 )) && width=5
  printf -v line '%*s' "$((width-3))" ''
  printf '\n  %s%s%s\n  %s%s%s\n' "$blue" "$1" "$reset" "$gray" "${line// /─}" "$reset"
}

row() {
  local color=$cyan
  case "$1" in uninstall|*delete) color=$orange ;; esac
  printf '    %s%-16s%s %s\n' "$color" "$1" "$reset" "$2"
}

example() {
  printf '    %s$ meridian %s%s\n' "$purple" "$1" "$reset"
}

actions() {
  section 'GESTION DES UTILISATEURS'
  case ${1:-all} in all|add) row 'user add' 'Créer un administrateur' ;; esac
  case ${1:-all} in all|passwd) row 'user passwd' 'Réinitialiser le mot de passe' ;; esac
  case ${1:-all} in all|rename) row 'user rename' 'Renommer le compte' ;; esac
  case ${1:-all} in all|disable) row 'user disable' 'Désactiver le compte' ;; esac
  case ${1:-all} in all|enable) row 'user enable' 'Réactiver le compte' ;; esac
  case ${1:-all} in all|delete) row 'user delete' 'Supprimer le compte sans effacer ses patrimoines' ;; esac
}

usage() {
  printf '\n  %s◆ MERIDIAN%s — meridian <commande> [arguments]\n' "$cyan" "$reset"
  printf '\n  %sSERVICE & DIAGNOSTIC%s\n' "$blue" "$reset"
  row 'start / stop' 'Démarrer / arrêter'
  row restart 'Redémarrer'
  row status 'État du conteneur'
  row 'logs [-f] [N]' 'Logs Uvicorn (100 lignes par défaut)'
  printf '\n  %sACCÈS & UTILISATEURS%s\n' "$blue" "$reset"
  row 'url / code' 'URL Tailscale / code d’activation'
  row api-keys 'Clés API (confidentiel)'
  row accounts 'Comptes et patrimoines'
  row users 'Administrateurs'
  row 'user --help' 'Gestion des administrateurs'
  printf '\n  %sMAINTENANCE & AIDE%s\n' "$blue" "$reset"
  row update 'Mettre à jour (sans sudo)'
  row uninstall 'Désinstaller'
  row '--version' 'Révision Git'
  row '--help' 'Aide'
  printf '\n'
}

user_usage() {
  local action=${1:-} args='<identifiant>'
  case $action in
    '') args+=' [nouvel_identifiant]' ;;
    rename) args+=' <nouvel_identifiant>' ;;
  esac
  section 'MERIDIAN · COMPTES DE CONNEXION'
  printf '    meridian user %s%s %s%s\n' "$gold" "${action:-<action>}" "$args" "$reset"
  actions "$action"
  section EXEMPLES
  case $action in
    '') example 'user add secours'; example 'user rename secours admin-secours' ;;
    rename) example 'user rename steve steve_admin' ;;
    *) example "user $action steve" ;;
  esac
  printf '\n  Le mot de passe se saisit à l’invite.\n  Le dernier administrateur actif est protégé.\n\n'
}

if (( $# == 0 )) || [[ $# == 1 && $1 == @(help|-h|--help) ]]; then
  usage
  exit 0
fi
if [[ $1 == user || $1 == users ]]; then
  if [[ $# == 2 && $2 == @(help|-h|--help) ]] || [[ $1 == user && $# == 1 ]]; then
    user_usage
    exit 0
  fi
  if [[ $1 == users ]]; then
    [[ $# -eq 1 ]] || { user_usage >&2; exit 2; }
    set -- list
  else
    shift
    if [[ $1 == @(add|passwd|rename|disable|enable|delete) ]]; then
      if [[ $# == 2 && $2 == @(-h|--help) ]]; then
        user_usage "$1"
        exit 0
      fi
      if [[ $# == 1 || ( $1 == rename && $# == 2 ) ]]; then
        printf '[ERREUR] Identifiant manquant.\n' >&2
        user_usage "$1" >&2
        exit 2
      fi
    fi
    case "${1:-}" in
      rename) [[ $# -eq 3 ]] || { user_usage >&2; exit 2; } ;;
      add|passwd|disable|enable|delete) [[ $# -eq 2 ]] || { user_usage >&2; exit 2; } ;;
      *) user_usage >&2; exit 2 ;;
    esac
  fi
  cd /opt/meridian-lite
  sudo -k
  sudo -v
  # A one-shot container can recover accounts even when the web service is stopped.
  exec sudo docker compose -p meridian-lite run --rm --no-deps app python -m portfolio.users "$@"
fi
if [[ $1 == logs ]]; then
  shift
  follow=0
  lines=100
  seen_lines=0
  for arg in "$@"; do
    case "$arg" in
      -f|--follow) follow=1 ;;
      -h|--help) printf 'Usage : meridian logs [-f|--follow] [N]\nN : nombre de lignes (100 par défaut).\n'; exit 0 ;;
      *)
        if [[ ! $arg =~ ^[1-9][0-9]{0,5}$ || $seen_lines == 1 ]]; then
          printf 'Usage : meridian logs [-f] [N]\n' >&2
          exit 2
        fi
        lines=$arg
        seen_lines=1
        ;;
    esac
  done
  cd /opt/meridian-lite
  if (( follow )); then
    exec sudo docker compose -p meridian-lite logs --tail "$lines" --timestamps --follow app
  fi
  exec sudo docker compose -p meridian-lite logs --tail "$lines" --timestamps app
fi
if [[ $# -ne 1 ]]; then
  usage >&2
  exit 2
fi
case "$1" in
  --version)
    revision=$(git -C /opt/meridian-lite rev-parse --short HEAD 2>/dev/null || echo indisponible)
    printf 'Meridian · révision Git %s\n' "$revision"
    ;;
  url)
    if ! command -v tailscale >/dev/null; then
      echo "Tailscale est introuvable." >&2
      exit 1
    fi
    cd /opt/meridian-lite
    if ! binding=$(sudo docker compose -p meridian-lite port app 8000); then
      echo "Impossible de déterminer le port Meridian." >&2
      exit 1
    fi
    port=${binding##*:}
    [[ $port =~ ^[0-9]+$ ]] || exit 1
    if json_status=$(sudo tailscale serve status --json 2>/dev/null); then
      urls=$(printf '%s' "$json_status" | sudo docker compose -p meridian-lite exec -T app python -m portfolio.serve_url "$port")
      if [[ -z $urls ]]; then
        echo "Aucune destination locale Serve reconnue pour Meridian." >&2
        exit 1
      fi
      section 'URL TAILSCALE SERVE'
      printf '%s\n' "$urls"
      exit 0
    fi
    if ! serve_status=$(sudo tailscale serve status); then
      echo "Impossible de lire la configuration Tailscale Serve." >&2
      exit 1
    fi
    urls=$(printf '%s\n' "$serve_status" | awk -v port="$port" '
      /^https?:\/\// { url=$1 }
      /proxy / && url != "" {
        target=$NF
        if (target ~ ("^http://(localhost|127[.]0[.]0[.]1):" port "/?$")) {
          path=""
          for(i=1;i<=NF;i++) if($i ~ /^\//) {path=$i;break}
          if(path=="/") path=""
          print url path
        }
      }' | sort -u)
    if [[ -z $urls ]]; then
      echo "Aucune URL Tailscale Serve trouvée pour le port Meridian $port." >&2
      exit 1
    fi
    section 'URL TAILSCALE SERVE'
    printf '%s\n\n' "$urls"
    ;;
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
  api-keys)
    if [[ ! -t 0 || ! -t 1 ]]; then
      echo "Terminal interactif obligatoire." >&2
      exit 1
    fi
    cd /opt/meridian-lite
    sudo -k
    sudo -v
    printf 'Clés API confidentielles — ne pas partager.\n'
    sudo docker compose -p meridian-lite exec app python -m portfolio.admin api-keys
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
    exec env MERIDIAN_KEEP_SCREEN=1 /usr/local/bin/meridian status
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
  *)
    printf 'Commande inconnue « %s ». Consultez meridian --help.\n' "$1" >&2
    exit 2
    ;;
esac
