#!/usr/bin/bash
# Local image and isolated synthetic fixtures only. Does not start Compose.
set -euo pipefail
cd "$(dirname "$0")/.."
docker run --network none --rm -i -e PYTHONPATH=/app "${1:-meridian-review-app}" /bin/sh -ec '
  mkdir /tmp/qa
  tar -xf - -C /tmp/qa
  cd /tmp/qa
  python -m unittest discover -s /app/portfolio -t /app
  python -m unittest discover -s tests
  python tests/verify_archive.py
  python tests/verify_m10_archive.py
  python tests/verify_sheets.py
' < <(tar -cf - tests/fixtures tests/*.py)
