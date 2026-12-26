#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
swiftc -parse-as-library macos/PostWindow.swift tests/post_window_test.swift -o "$out/post"
"$out/post" "$@"
