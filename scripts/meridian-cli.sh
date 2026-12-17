#!/usr/bin/bash
# Meridian CLI managed v1
set -euo pipefail
if [[ $# -ne 1 ]]; then
  echo "Usage : meridian {start|stop|restart|status}" >&2
  exit 2
fi
cd /opt/meridian-lite
case "$1" in
  start) sudo docker compose start app ;;
  stop) sudo docker compose stop app ;;
  restart) sudo docker compose restart app ;;
  status) sudo docker compose ps -a app ;;
  *) echo "Usage : meridian {start|stop|restart|status}" >&2; exit 2 ;;
esac
