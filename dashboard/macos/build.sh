#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
dir=AquaIntel.app/Contents
mkdir -p "$dir/MacOS"
swiftc -parse-as-library -module-cache-path "${TMPDIR:-/tmp}/aquaintel-modules" macos/App.swift -o "$dir/MacOS/AquaIntel"
cat > "$dir/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>com.aquastudio.aquaintel</string>
<key>CFBundleExecutable</key><string>AquaIntel</string>
<key>CFBundleName</key><string>AquaIntel</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
PLIST
plutil -lint "$dir/Info.plist"
codesign --force --sign - AquaIntel.app
codesign --verify --strict AquaIntel.app
