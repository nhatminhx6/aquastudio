#!/bin/bash
# Mở trên Mac mini. Tự cài mọi thứ để Mac mini làm kho dữ liệu chung cho MacBook và iPhone.
# Không cần mật khẩu máy. Chỉ có đăng nhập Tailscale và đồng ý bật Funnel là phải tự bấm. Chạy lại bao nhiêu lần cũng được.
# Đổi khóa: setup_mini.command new-key. Gỡ: setup_mini.command remove
cd "$(dirname "$0")/.." || exit 1

NAME=com.aquastudio.aquaintel.tailscale
HOME_TS="$HOME/Library/Application Support/AquaIntelTailscale"
SOCKET="$HOME_TS/tailscaled.sock"
AGENT="$HOME/Library/LaunchAgents/$NAME.plist"
DOMAIN="gui/$(id -u)"

fail() { echo; echo "DỪNG: $1"; exit 1; }

# Show the output and open Tailscale's own links. Over SSH the link is only printed.
with_links() {
  "$@" 2>&1 </dev/null | while IFS= read -r line; do
    printf '%s\n' "$line"
    if [[ -z "$SSH_CONNECTION" && "$line" =~ https://login\.tailscale\.com/[^[:space:]]+ ]]; then
      /usr/bin/open "${BASH_REMATCH[0]}"
    fi
  done
  return "${PIPESTATUS[0]}"
}

running() { tailscale status --json 2>/dev/null </dev/null | grep -q '"BackendState": *"Running"'; }

find_brew() {
  local b
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do [[ -x "$b" ]] && { echo "$b"; return; }; done
  return 1
}

# tailscaled runs as this user, without a VPN interface, so macOS asks for no password and no permission.
install_tailscale() {
  local brew prefix
  brew=$(find_brew) || fail "Mac này chưa có Homebrew. Cài từ https://brew.sh rồi chạy lại."
  prefix=$("$brew" --prefix)/opt/tailscale
  if [[ ! -x "$prefix/bin/tailscaled" ]]; then
    echo "Đang cài Tailscale…"
    HOMEBREW_NO_INSTALL_UPGRADE=1 HOMEBREW_NO_INSTALL_CLEANUP=1 HOMEBREW_NO_ASK=1 "$brew" install tailscale </dev/null || fail "Homebrew chưa cài được Tailscale."
  fi
  mkdir -p "$HOME_TS/bin" "$HOME/Library/LaunchAgents" && chmod 700 "$HOME_TS" || fail "Không tạo được $HOME_TS"
  printf '#!/bin/bash\nexec "%s/bin/tailscale" --socket="%s" "$@"\n' "$prefix" "$SOCKET" > "$HOME_TS/bin/tailscale"
  chmod 755 "$HOME_TS/bin/tailscale"
  tailscale version >/dev/null 2>&1 </dev/null || fail "Tailscale vừa cài không chạy được."
  if tailscale status --json >/dev/null 2>&1 </dev/null; then return; fi
  cat > "$AGENT" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>$NAME</string>
<key>ProgramArguments</key><array>
<string>$prefix/bin/tailscaled</string>
<string>--tun=userspace-networking</string>
<string>--socket=$SOCKET</string>
<string>--statedir=$HOME_TS</string>
</array>
<key>RunAtLoad</key><true/>
<key>KeepAlive</key><true/>
<key>ThrottleInterval</key><integer>15</integer>
<key>StandardOutPath</key><string>$HOME_TS/tailscaled.log</string>
<key>StandardErrorPath</key><string>$HOME_TS/tailscaled.log</string>
</dict></plist>
PLIST
  launchctl bootout "$DOMAIN/$NAME" 2>/dev/null
  launchctl enable "$DOMAIN/$NAME"
  local i
  for i in 1 2 3 4 5; do launchctl bootstrap "$DOMAIN" "$AGENT" 2>/dev/null && break; sleep 2; done
  for i in {1..20}; do tailscale status --json >/dev/null 2>&1 </dev/null && return; sleep 1; done
  fail "Tailscale chưa chạy được. Xem $HOME_TS/tailscaled.log"
}

# A normal quit, so the app can still refuse while it is making a video. Never a forced one.
restart_app() {
  local pid i
  pid=$(pgrep -x AquaIntel | head -1)
  if [[ -n "$pid" ]]; then
    /usr/bin/osascript -l JavaScript -e "ObjC.import('AppKit'); const a=$.NSRunningApplication.runningApplicationWithProcessIdentifier($pid); a.isNil() ? false : a.terminate" >/dev/null 2>&1 </dev/null
    for i in {1..20}; do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
    if kill -0 "$pid" 2>/dev/null; then
      echo "AquaIntel chưa thoát. Tự thoát rồi mở lại app để dùng bản mới."
      return 1
    fi
  fi
  /usr/bin/open "$PWD/AquaIntel.app"
}

main() {
  export PATH="$HOME_TS/bin:$PATH"
  if [[ "$1" == remove ]]; then
    macos/iphone_server.command remove </dev/null
    launchctl bootout "$DOMAIN/$NAME" 2>/dev/null
    rm -f "$AGENT"
    echo "Đã tắt Tailscale chạy nền. Dữ liệu AquaIntel còn nguyên."
    return
  fi
  [[ -z "$1" || "$1" == new-key ]] || fail "Không hiểu lệnh: $1"
  [[ -d AquaIntel.app && -x .venv/bin/python ]] || fail "Thiếu AquaIntel.app hoặc .venv trong $PWD"
  [[ ! -e .aquaintel/mini.json ]] || fail "Máy này đang là client. Chỉ chạy file này trên Mac mini."
  echo "1/4 Tailscale"
  running || install_tailscale
  echo "2/4 Đăng nhập Tailscale"
  if ! running; then
    echo "Mở link bên dưới rồi đăng nhập. Script tự chạy tiếp khi xong."
    with_links tailscale up --hostname=aquaintel --accept-dns=false || fail "Chưa đăng nhập được Tailscale. Chạy lại file này."
  fi
  echo "3/4 Máy chủ và địa chỉ cố định"
  with_links macos/iphone_server.command "${1:-install}" || fail "Chưa mở được địa chỉ. Làm theo dòng báo ở trên rồi chạy lại file này."
  echo "4/4 Mở lại AquaIntel"
  restart_app || exit 1
  echo; echo "XONG. Mac mini đã là kho dữ liệu chung."
}

# remote_control.command borrows the functions above.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then main "$@"; exit; fi
