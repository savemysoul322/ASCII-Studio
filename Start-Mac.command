#!/bin/bash
cd "$(dirname "$0")"
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3,11))' 2>/dev/null; then
  echo 'Install Python 3.11+ for YouTube. Opening offline mode.'
  open www/index.html; exit 1
fi
[ -x .venv/bin/python ] || python3 -m venv .venv || exit 1
. .venv/bin/activate
python -c 'import sys; sys.exit(sys.version_info < (3,11))' || { echo 'Rename .venv and restart'; exit 1; }
python -m pip install -U 'yt-dlp[default]' || echo 'Update failed. Local files still work.'
python server.py --check-youtube || echo 'Install Deno 2.3+ or Node.js 22+ for YouTube.'
python server.py --open "$@"
