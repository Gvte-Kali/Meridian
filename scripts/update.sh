#!/usr/bin/bash
source "$(dirname -- "$0")/common.sh"
git pull --ff-only
exec scripts/install.sh --engine-only
