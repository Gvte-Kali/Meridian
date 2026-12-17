#!/usr/bin/bash
# Meridian CLI managed v1
set -euo pipefail

usage() {
  cat <<'HELP'
Meridian
  meridian <commande> [arguments]

Service
  status       Voir l’état du service
  start        Démarrer Meridian
  stop         Arrêter Meridian
  restart      Redémarrer Meridian

Accès et patrimoines
  code         Afficher le code de première activation
  users        Lister les administrateurs et leur état
  user         Gérer les comptes de connexion
  accounts     Lister les comptes et les patrimoines

Maintenance
  update       Mettre à jour sans effacer les données
  uninstall    Ouvrir le menu de désinstallation

Aide
  meridian user --help    Voir les actions sur les comptes
  meridian --help         Afficher cette aide
HELP
}

user_usage() {
  cat <<'HELP'
Meridian · Comptes de connexion
  meridian users
  meridian user <action> <nom> [nouveau]

Actions
  add <nom>               Créer un administrateur
  passwd <nom>            Réinitialiser le mot de passe
  rename <nom> <nouveau>  Renommer le compte
  disable <nom>           Désactiver le compte
  enable <nom>            Réactiver le compte
  delete <nom>            Supprimer le compte

Exemples
  meridian user add secours
  meridian user rename secours admin-secours

Le mot de passe se saisit à l’invite.
Le dernier administrateur actif est protégé.
La suppression du compte préserve les patrimoines.
HELP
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
  *)
    printf 'Commande inconnue « %s ». Consultez meridian --help.\n' "$1" >&2
    exit 2
    ;;
esac
