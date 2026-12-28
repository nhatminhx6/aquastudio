#!/bin/bash
# Mở trên Mac mini. Bật máy chủ cho app iPhone, chạy nền và tự bật lại khi đăng nhập.
cd "$(dirname "$0")/.." || exit 1
for py in .venv/bin/python "$HOME/Library/Application Support/AquaIntelHub/python/bin/python3" /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if [[ -x "$py" ]] && "$py" -c 'import sys; assert sys.version_info>=(3,12); import aquaintel.door' 2>/dev/null; then
    exec "$py" -m aquaintel.door "${1:-install}"
  fi
done
echo "Chưa có Python 3.12 trở lên. Cài từ https://www.python.org/downloads/macos/ rồi mở lại file này."
exit 1
