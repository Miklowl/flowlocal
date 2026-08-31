#!/bin/bash
# Install and start the FlowLocal LaunchAgent (auto-start at login).
# Expects: FlowLocal.app built (scripts/build_app.sh) and .venv set up.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP_BIN="$HOME/Applications/FlowLocal.app/Contents/MacOS/flowlocal"
PLIST="$HOME/Library/LaunchAgents/com.kike.flowlocal.plist"
SITE_PACKAGES="$(ls -d "$PROJECT_DIR"/.venv/lib/python3.*/site-packages | tail -1)"

if [[ ! -f "$APP_BIN" ]]; then
    echo "FlowLocal.app fehlt — erst scripts/build_app.sh ausführen" >&2
    exit 1
fi

mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.kike.flowlocal</string>
    <key>ProgramArguments</key>
    <array>
        <string>$APP_BIN</string>
        <string>-m</string>
        <string>flowlocal</string>
    </array>
    <key>WorkingDirectory</key>
    <string>$PROJECT_DIR</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PYTHONPATH</key>
        <string>$SITE_PACKAGES</string>
    </dict>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>ProcessType</key>
    <string>Interactive</string>
    <key>StandardOutPath</key>
    <string>$HOME/Library/Logs/flowlocal.log</string>
    <key>StandardErrorPath</key>
    <string>$HOME/Library/Logs/flowlocal.log</string>
</dict>
</plist>
EOF

launchctl bootout "gui/$(id -u)/com.kike.flowlocal" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "OK: LaunchAgent installiert und gestartet (Log: ~/Library/Logs/flowlocal.log)"
echo "Beim ersten Start fragt macOS nach Bedienungshilfen und Mikrofon — beides erlauben."
