#!/bin/sh
# Start the TrackMapper web service manually.
# Optional arguments are passed to server.py, e.g. --port 8080.
cd "$(dirname "$0")/.." || exit 1
exec python3 server.py "$@"
