#!/bin/sh
# installs the TrackMapper web service as a launchd agent (macOS).
# the service starts at login and is restarted if it crashes.
set -e

REPO="$(cd "$(dirname "$0")/.." && pwd)"
PLIST_SRC="$REPO/scripts/com.trackmapper.plist"
PLIST_DST="$HOME/Library/LaunchAgents/com.trackmapper.plist"

mkdir -p "$HOME/Library/LaunchAgents" "$HOME/.TrackMapper"

# substitute the repo path and expand "~" to the absolute home path
# (launchd does not expand ~ in StandardOutPath/StandardErrorPath)
sed "s|@REPO@|$REPO|g; s|~|$HOME|g" "$PLIST_SRC" > "$PLIST_DST"

launchctl unload "$PLIST_DST" 2>/dev/null || true
launchctl load "$PLIST_DST"

echo "TrackMapper service installed and started."
echo "  web frontend:  http://localhost:8000/"
echo "  log:           ~/.TrackMapper/server.log"
echo ""
echo "to stop:   launchctl unload $PLIST_DST"
echo "to remove: rm $PLIST_DST"
