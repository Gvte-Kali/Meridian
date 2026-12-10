#!/usr/bin/bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
engine=(docker compose -f compose.engine.yaml)
base=(docker compose -f compose.yaml)
