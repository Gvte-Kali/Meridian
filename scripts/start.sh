#!/usr/bin/bash
source "$(dirname -- "$0")/common.sh"
"${engine[@]}" up -d --wait engine web
