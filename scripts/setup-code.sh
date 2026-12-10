#!/usr/bin/bash
source "$(dirname -- "$0")/common.sh"
"${engine[@]}" exec -T engine sh -ec 'printf "%s\n" "$WEB_SETUP_CODE"'
