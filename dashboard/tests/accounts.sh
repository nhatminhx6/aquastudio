#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
swiftc -parse-as-library macos/Accounts.swift tests/accounts_test.swift -o "$out/accounts"
"$out/accounts"
