#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
dir=AquaIntel.app/Contents
mkdir -p "$dir/MacOS" "$dir/Resources"
cp macos/AquaIntel.icns "$dir/Resources/AquaIntel.icns"
cp macos/watermark.png "$dir/Resources/watermark.png"
# Swap in a finished binary so a running copy keeps its own file.
swiftc -O -parse-as-library -module-cache-path "${TMPDIR:-/tmp}/aquaintel-modules" macos/App.swift macos/Accounts.swift macos/PostWindow.swift macos/VideoEngine.swift macos/VideoColor.swift macos/VideoEditor.swift -o "$dir/MacOS/AquaIntel.new"
python3 -I tests/async_frames.py "$dir/MacOS/AquaIntel.new"
mv -f "$dir/MacOS/AquaIntel.new" "$dir/MacOS/AquaIntel"
cat > "$dir/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>com.aquastudio.aquaintel</string>
<key>CFBundleExecutable</key><string>AquaIntel</string>
<key>CFBundleName</key><string>AquaIntel</string>
<key>CFBundleIconFile</key><string>AquaIntel.icns</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
PLIST
plutil -lint "$dir/Info.plist"
codesign --force --sign - AquaIntel.app
codesign --verify --strict AquaIntel.app
