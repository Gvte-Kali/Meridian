#!/usr/bin/bash
source "$(dirname -- "$0")/common.sh"
scripts/backup.sh
git pull --ff-only
exec scripts/install.sh --engine-only
