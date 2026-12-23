#!/bin/bash
set -euo pipefail
umask 077
trap 'echo "Cài đặt bị gián đoạn ở dòng $LINENO. Chạy lại file để thử lại." >&2' ERR
echo "AquaIntel · Cài trung tâm đồng bộ Mac mini"
base="$HOME/Library/Application Support/AquaIntelHub"
mkdir -p "$base"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
line="$(awk '/^__AQUA_PAYLOAD__$/{print NR+1;exit}' "$0")"
tail -n +"$line" "$0" | /usr/bin/base64 -D | /usr/bin/tar -xzf - -C "$work"
cd "$work"
if [[ -f "$base/mini/cert.pem" ]] && ! cmp -s "$base/mini/cert.pem" pair/cert.pem; then
  echo "Mac mini đã ghép với bộ cài khác. Giữ nguyên cấu hình cũ."
  exit 1
fi
engine="syncthing-macos-universal-v2.2.0"
if [[ ! -x "$base/$engine/syncthing" ]]; then
  echo "Đang tải bộ kết nối Wi-Fi và Internet…"
  url="https://release.syncthingcdn.net/v2.2.0/$engine.zip"
  /usr/bin/curl --retry 3 --connect-timeout 15 -fsSL "$url" -o engine.zip || /usr/bin/curl --retry 2 -fsSL "https://github.com/syncthing/syncthing/releases/download/v2.2.0/$engine.zip" -o engine.zip
  echo "1bba6d628e0a5598aa24422ab9ccd0045f2bbfdd136468995991848085e3ea08  engine.zip" | /usr/bin/shasum -a 256 -c -
  /usr/bin/unzip -qo engine.zip -d "$base"
fi
py=""
for p in "$base/python/bin/python3" "$HOME/Projects/personal/aquastudio/dashboard/.venv/bin/python" /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
  if [[ "$p" == /usr/bin/python3 ]] && ! /usr/bin/xcode-select -p >/dev/null 2>&1; then continue; fi
  if [[ -x "$p" ]] && "$p" -B -c 'import sys,sqlite3,aquaintel.ui; assert sys.version_info>=(3,9)' >/dev/null 2>&1; then py="$p"; break; fi
done
if [[ -z "$py" ]]; then
  echo "Đang chuẩn bị Python cho AquaIntel…"
  arch=x86_64
  if [[ "$(/usr/bin/uname -m)" == arm64 ]]; then arch=aarch64; fi
  /usr/bin/curl -fsSL --retry 3 "https://releases.astral.sh/github/python-build-standalone/releases/download/20260510/cpython-3.12.13%2B20260510-$arch-apple-darwin-install_only_stripped.tar.gz" -o python.tgz
  /usr/bin/tar -xzf python.tgz -C "$base"
  py="$base/python/bin/python3"
fi
cp -R aquaintel pair mini_install.py "$base/"
cd "$base"
"$py" mini_install.py
echo "Có thể đóng cửa sổ này. Dịch vụ tự chạy lại khi đăng nhập Mac mini."
exit 0
__AQUA_PAYLOAD__
