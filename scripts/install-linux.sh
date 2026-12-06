#!/bin/sh
# installs the TrackMapper web service as a systemd user unit (Linux).
set -e

REPO="$(cd "$(dirname "$0")/.." && pwd)"
UNIT_DST="$HOME/.config/systemd/user/trackmapper.service"

mkdir -p "$HOME/.config/systemd/user"

# substitute the home path
sed "s|%h|$HOME|g" "$REPO/scripts/trackmapper.service" > "$UNIT_DST"

systemctl --user daemon-reload
systemctl --user enable --now trackmapper

echo "TrackMapper service installed and started."
echo "  web frontend:  http://localhost:8000/"
echo "  logs:          journalctl --user -u trackmapper -f"
echo ""
echo "to stop:   systemctl --user stop trackmapper"
echo "to remove: systemctl --user disable --now trackmapper && rm $UNIT_DST"
