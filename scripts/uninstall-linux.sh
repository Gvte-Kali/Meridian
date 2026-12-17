#!/usr/bin/bash
# Désinstallation serveur Linux ; les données sont conservées par défaut.
set -euo pipefail
target=/opt/meridian-lite
blue='' amber='' red='' reset=''
if [[ -t 1 && "${TERM:-dumb}" != dumb && -z "${NO_COLOR+x}" ]]; then
  blue=$'\033[1;34m'; amber=$'\033[1;33m'; red=$'\033[1;31m'; reset=$'\033[0m'
fi
section() { printf '\n%s%s%s\n\n' "$blue" "$1" "$reset"; }
ok() { printf '%s[OK]%s %s\n' "$blue" "$reset" "$1"; }
warn() { printf '%s[ATTENTION]%s %s\n' "$amber" "$reset" "$1" >&2; }
fail() { printf '%s[ERREUR]%s %s\n' "$red" "$reset" "$1" >&2; exit 1; }

section "========== MERIDIAN — Désinstallation Linux =========="
[[ $EUID -ne 0 && -t 0 ]] || fail "Lancez sans sudo depuis un terminal interactif."
[[ -d "$target/.git" && ! -L "$target" ]] || fail "Installation Meridian introuvable ou non reconnue."
[[ "$(git -C "$target" remote get-url origin)" == https://github.com/Gvte-Kali/Meridian.git ]] || fail "Dépôt non reconnu."
[[ -f "$target/compose.yaml" ]] || fail "Fichier Compose absent."
sudo -v
sudo docker info >/dev/null || fail "Docker ne répond pas."

section "01 — Choisir le type de désinstallation"
printf '%s\n' "1 — Standard : supprimer conteneur, réseau et code ; conserver le volume SQLite et une copie de .env." "2 — Complète : supprimer également le volume SQLite et la configuration locale." "0 — Annuler."
while true; do
  read -e -r -p "Choix [1/2/0] (Entrée = 1) : " choice || exit 1
  case "$choice" in ''|1) choice=1; break ;; 2) break ;; 0) exit 0 ;; *) warn "Saisir 1, 2 ou 0." ;; esac
done
warn "Le dossier $target sera supprimé. Copiez hors de ce dossier toutes les sauvegardes et fichiers personnels avant de continuer."
if [[ "$choice" == 2 ]]; then
  warn "Toutes les données de meridian-lite_data seront définitivement perdues."
  read -e -r -p "Saisir exactement SUPPRIMER pour confirmer : " answer || exit 1
  [[ "$answer" == SUPPRIMER ]] || { warn "Annulé."; exit 0; }
else
  read -e -r -p "Confirmer la désinstallation standard [o/N] : " answer || exit 1
  [[ "${answer,,}" == o || "${answer,,}" == oui ]] || exit 0
fi
section "02 — Configuration et accès HTTPS"
if [[ "$choice" == 1 && -f "$target/.env" ]]; then
  umask 077
  backup=$(mktemp "$HOME/meridian-env.XXXXXXXX")
  cp -- "$target/.env" "$backup"
  ok "Configuration conservée : $backup"
fi
# Laisser toutes les routes Tailscale en place par défaut. L'utilisateur
# vérifie et retire uniquement le proxy Meridian depuis la console.
if command -v tailscale >/dev/null; then
  sudo tailscale serve status || warn "Impossible de lire Serve."
  warn "Tailscale Serve est conservé. Si le proxy HTTPS 443 pointe uniquement vers Meridian, retirez-le avec sudo tailscale serve --https=443 off."
fi

section "03 — Suppression des ressources Docker"
cd "$target"
# Nom explicite pour ne jamais cibler un autre projet via COMPOSE_PROJECT_NAME.
sudo docker compose -p meridian-lite down --rmi local
if [[ "$choice" == 2 ]]; then
  if sudo docker volume inspect meridian-lite_data >/dev/null 2>&1; then
    [[ "$(sudo docker volume inspect --format '{{index .Labels "com.docker.compose.project"}}' meridian-lite_data)" == meridian-lite ]] || fail "Volume non reconnu ; suppression refusée."
    sudo docker volume rm meridian-lite_data
  fi
  ok "Volume de données supprimé."
else
  ok "Volume meridian-lite_data conservé."
fi
section "04 — Nettoyage CLI et fichiers"
if [[ -f /usr/local/bin/meridian && ! -L /usr/local/bin/meridian ]] && sudo grep -qFx '# Meridian CLI managed v1' /usr/local/bin/meridian; then
  sudo rm -- /usr/local/bin/meridian
fi
for rcfile in "$HOME/.bashrc" "${ZDOTDIR:-$HOME}/.zshrc"; do
  [[ -f "$rcfile" ]] || continue
  if grep -Fqx '# >>> Meridian CLI >>>' "$rcfile" && grep -Fqx '# <<< Meridian CLI <<<' "$rcfile"; then
    sed -i '/^# >>> Meridian CLI >>>$/,/^# <<< Meridian CLI <<<$/d' "$rcfile"
  fi
done
cd "$HOME"
sudo rm -rf -- "$target"
section "Désinstallation terminée"
ok "Docker, Tailscale et les autres projets ont été conservés."
printf '%s\n' "Si l'ancienne fonction est encore chargée : unset -f meridian (Bash), unfunction meridian (Zsh)."
