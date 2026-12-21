#!/bin/zsh
set -eu
cd "${0:A:h}"
[[ -x AquaIntel.app/Contents/MacOS/AquaIntel ]] || macos/build.sh
exec open AquaIntel.app
