#!/bin/sh
# T58: run the mock API and the volunteer desk in one container (Render, or any Docker host).
#   sh deploy/start.sh      -> mock API on 127.0.0.1:$MOCK_PORT (private), desk on 0.0.0.0:$PORT (public)
# Render sets PORT. Every start is a clean demo: state/ is reset, the mock API starts fresh.
set -e
cd "$(dirname "$0")/.."

MOCK_PORT="${MOCK_PORT:-8787}"
export MOCK_API="http://127.0.0.1:${MOCK_PORT}"
python3 mock-api/server.py --host 127.0.0.1 --port "$MOCK_PORT" &

# Wait (up to ~10 s) until the mock answers, so the first page view never sees "connection refused".
i=0
until python3 -c "import os, urllib.request; urllib.request.urlopen(os.environ['MOCK_API'] + '/', timeout=1)" 2>/dev/null; do
  i=$((i + 1)); [ "$i" -ge 50 ] && { echo "mock API did not start" >&2; exit 1; }
  sleep 0.2
done

export QWELL_HOST="${QWELL_HOST:-0.0.0.0}"
export QWELL_PORT="${PORT:-8800}"
exec python3 -m app.main --reset
