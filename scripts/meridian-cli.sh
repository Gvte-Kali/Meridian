#!/usr/bin/bash
# Meridian CLI managed v1
set -euo pipefail

usage() {
  printf '%s\n' "Usage : meridian {start|stop|restart|status|uninstall}"
}
if [[ $# -ne 1 ]]; then
  usage >&2
  exit 2
fi
case "$1" in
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
