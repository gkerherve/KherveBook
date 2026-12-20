#!/bin/bash
# Build a double-clickable "kBook.app" that runs this checkout's source
# with the repo's .venv and opens the most recent notebook (--recent), so
# the icon always starts the latest code where you left off. Its icon is
# packaging/khervebook.icns (run packaging/make_icon.py first).
#
# Usage: packaging/make_mac_launcher.sh [destination-dir ...]
#        (default: ~/Applications and the Desktop APPS folder)
#
# Copyright (C) 2026 Gwilherm Kerherve
# Licensed under the GNU General Public License v3.0 (see LICENSE).
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
PY="$REPO/.venv/bin/python"
ICNS="$REPO/packaging/khervebook.icns"

[ -x "$PY" ] || { echo "missing $PY — create the venv first" >&2; exit 1; }
[ -f "$ICNS" ] || { echo "missing $ICNS — run packaging/make_icon.py" >&2; exit 1; }

if [ "$#" -eq 0 ]; then
  set -- "$HOME/Applications" "$HOME/Desktop/APPS"
fi

for DEST in "$@"; do
  APP="$DEST/kBook.app"
  mkdir -p "$DEST"
  rm -rf "$APP"
  mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

  cat > "$APP/Contents/MacOS/kBook" <<EOF
#!/bin/bash
cd "$REPO"
export PATH="\$HOME/bin:/opt/homebrew/bin:/usr/local/bin:\$PATH"
mkdir -p "\$HOME/Library/Logs"
exec "$PY" -m khervebook --recent "\$@" >>"\$HOME/Library/Logs/KherveBook.log" 2>&1
EOF
  chmod +x "$APP/Contents/MacOS/kBook"

  cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleExecutable</key><string>kBook</string>
	<key>CFBundleIdentifier</key><string>io.github.gkerherve.khervebook.dev</string>
	<key>CFBundleName</key><string>kBook</string>
	<key>CFBundleDisplayName</key><string>kBook</string>
	<key>CFBundleIconFile</key><string>kBook</string>
	<key>CFBundlePackageType</key><string>APPL</string>
	<key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
	<key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
EOF
  cp "$ICNS" "$APP/Contents/Resources/kBook.icns"

  codesign --force --sign - "$APP" >/dev/null 2>&1 || true
  touch "$APP"
  echo "Created $APP"
done
