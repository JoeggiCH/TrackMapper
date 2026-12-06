#!/bin/sh
# Start the TrackMapper web service manually.
# Optional arguments are passed to server.py, e.g. --port 8080.
cd "$(dirname "$0")/.." || exit 1
# prefer the project venv (needs Python >= 3.10 for the 'match' statements);
# fall back to whatever python3 provides
if [ -x ".venv/bin/python" ]; then
    exec .venv/bin/python server.py "$@"
fi
exec python3 server.py "$@"
