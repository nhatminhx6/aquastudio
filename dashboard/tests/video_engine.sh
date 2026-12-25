#!/bin/sh
# Native video engine check, compiled with -O like the real app. Optional argument: folder that keeps the rendered samples.
set -eu
cd "$(dirname "$0")/.."
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
out="${1:-$work/out}"
mkdir -p "$out"
swiftc -O -parse-as-library -module-cache-path "${TMPDIR:-/tmp}/aquaintel-modules" macos/VideoEngine.swift macos/VideoColor.swift tests/video_engine.swift -o "$work/test" 2>"$work/log" || { cat "$work/log"; exit 1; }
cp macos/watermark.png "$work/watermark.png"
python3 -I tests/async_frames.py "$work/test"
"$work/test" "$out"
