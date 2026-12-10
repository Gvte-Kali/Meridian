#!/usr/bin/bash
source "$(dirname -- "$0")/common.sh"
docker compose version
docker ps --filter network=meridian_net --format 'table {{.Names}}\t{{.Status}}'
"${engine[@]}" exec -T engine python -m engine.healthcheck
