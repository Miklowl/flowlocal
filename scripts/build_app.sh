#!/bin/bash
# Build ~/Applications/FlowLocal.app — a minimal app bundle wrapping the
# python.org framework Python with its own Info.plist.
#
# Why: launchd agents get their own TCC identity. The framework Python.app
# has no NSMicrophoneUsageDescription, so macOS silently denies the mic
# (recordings are all zeros, no prompt). A dedicated bundle with the right
# Info.plist makes macOS show proper permission prompts for "FlowLocal".
#
# Note: re-running this script re-signs the bundle, which invalidates
# previously granted permissions (Mikrofon, Bedienungshilfen) — re-grant them.
set -euo pipefail

FRAMEWORK="/Library/Frameworks/Python.framework/Versions"
PY_VERSION="$(ls "$FRAMEWORK" | grep -E '^3\.[0-9]+$' | sort -V | tail -1)"
PY_BIN="$FRAMEWORK/$PY_VERSION/Resources/Python.app/Contents/MacOS/Python"
APP="$HOME/Applications/FlowLocal.app"

if [[ ! -f "$PY_BIN" ]]; then
    echo "Kein python.org Framework-Python gefunden unter $FRAMEWORK" >&2
    echo "Installiere Python von https://www.python.org/downloads/" >&2
    exit 1
fi

echo "Baue $APP mit Python $PY_VERSION"
mkdir -p "$APP/Contents/MacOS"
cp "$PY_BIN" "$APP/Contents/MacOS/flowlocal"

cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>FlowLocal</string>
    <key>CFBundleDisplayName</key>
    <string>FlowLocal</string>
    <key>CFBundleIdentifier</key>
    <string>com.kike.flowlocal</string>
    <key>CFBundleExecutable</key>
    <string>flowlocal</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0</string>
    <key>CFBundleVersion</key>
    <string>1</string>
    <key>LSUIElement</key>
    <true/>
    <key>NSMicrophoneUsageDescription</key>
    <string>FlowLocal nimmt dein Diktat über das Mikrofon auf.</string>
</dict>
</plist>
EOF

# codesign rejects foreign files (pyvenv.cfg, symlinks) inside the bundle;
# the venv is wired up via PYTHONPATH in the LaunchAgent plist instead.
codesign --force --sign - --identifier com.kike.flowlocal "$APP"
echo "OK: $APP gebaut und ad-hoc signiert"
