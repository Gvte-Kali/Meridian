#!/usr/bin/bash
source "$(dirname -- "$0")/common.sh"
docker compose version
docker ps --filter network=meridian_net --format 'table {{.Names}}\t{{.Status}}'
"${engine[@]}" exec -T engine python -m engine.healthcheck
"${engine[@]}" exec -T web python -c 'from urllib.request import urlopen; print(urlopen("http://127.0.0.1:8000/healthz", timeout=5).read().decode())'
