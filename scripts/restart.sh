#!/usr/bin/bash
source "$(dirname -- "$0")/common.sh"
"${engine[@]}" restart engine web
exec scripts/diagnostic.sh
