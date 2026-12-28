#!/bin/bash
# Mở trên MacBook. Chuyển AquaIntel trên máy này sang dùng thẳng dữ liệu của Mac mini.
cd "$(dirname "$0")/.." || exit 1
if [[ ! -x .venv/bin/python ]]; then
  echo "Thiếu .venv trong thư mục dashboard."
  exit 1
fi
exec .venv/bin/python -m aquaintel.remote "${1:-connect}"
