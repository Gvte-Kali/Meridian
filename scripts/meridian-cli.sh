#!/usr/bin/bash
set -euo pipefail
cd /opt/meridian-lite
if [[ $# -ne 1 ]]; then
  echo "Usage : meridian {start|stop|restart|status}" >&2
  exit 2
fi
case "$1" in
  start) sudo docker compose start app ;;
  stop) sudo docker compose stop app ;;
  restart) sudo docker compose restart app ;;
  status) sudo docker compose ps -a app ;;
  *) echo "Usage : meridian {start|stop|restart|status}" >&2; exit 2 ;;
esac
