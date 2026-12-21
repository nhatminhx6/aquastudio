#!/bin/zsh
set -eu
cd "${0:A:h}"
if [[ "${CODEX_SANDBOX_NETWORK_DISABLED:-}" == 1 ]]; then
  echo "Sandbox không có mạng. Hãy chạy từ Terminal macOS."
  exit 1
fi
export PATH="/opt/homebrew/bin:$PATH"
if ! command -v node >/dev/null; then
  nodes=("$HOME"/.nvm/versions/node/v*/bin/node(Nn))
  (( ${#nodes} )) || { echo "Cần Node.js 20+"; exit 1; }
  export PATH="${nodes[-1]:h}:$PATH"
fi
[[ -x .venv/bin/python ]] || python3.12 -m venv .venv
[[ -f node_modules/playwright-core/cli.js ]] || pnpm install
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.browsers"
if ! node -e 'require("fs").accessSync(require("playwright-core").chromium.executablePath(),require("fs").constants.X_OK)' 2>/dev/null; then
  node node_modules/playwright-core/cli.js install chromium --no-shell
fi
url="${1:-}"
if [[ -z "$url" ]]; then
  read 'url?URL nhóm Facebook: '
fi
exec .venv/bin/python -m aquaintel collect --public --url "$url" --comments --limit 100 --output ./data
