#!/bin/bash
# Mở trên MacBook. Điều khiển Mac mini từ bất kỳ mạng nào: gõ "ssh mini".
# Xem màn hình: remote_control.command screen. Gỡ: remote_control.command remove
# Chỉ phải tự đăng nhập Tailscale, đúng tài khoản đang dùng trên Mac mini. Chạy lại bao nhiêu lần cũng được.
source "$(dirname "$0")/setup_mini.command" || exit 1

MINI=100.114.9.99   # Tailscale never changes this address.
MINI_USER=nhatminh
CONFIG="$HOME/.ssh/config"
BEGIN='# >>> aquastudio mini'
END='# <<< aquastudio mini'

drop_host() {
  [[ -f "$CONFIG" ]] && grep -qxF "$BEGIN" "$CONFIG" || return 0
  grep -qxF "$END" "$CONFIG" || fail "Khối aquastudio mini trong $CONFIG bị sửa dở. Xóa tay khối đó rồi chạy lại."
  local kept
  kept=$(mktemp) || fail "Không tạo được file tạm."
  # Written back in place, so permissions and links stay.
  sed "/^$BEGIN\$/,/^$END\$/d" "$CONFIG" > "$kept" && cat "$kept" > "$CONFIG" || fail "Không sửa được $CONFIG"
  rm -f "$kept"
}

add_host() {
  mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh"
  drop_host
  # First in the file: ssh keeps the first value it finds, and a "Host *" may come later.
  local rest=''
  [[ -f "$CONFIG" ]] && rest=$(cat "$CONFIG")
  { cat <<SSH
$BEGIN
Host mini
  HostName $MINI
  User $MINI_USER
  HostKeyAlias nhatminhs-mac-mini.local
  ProxyCommand "$HOME_TS/bin/tailscale" nc %h %p
  ConnectTimeout 20
  ServerAliveInterval 30
$END
SSH
    printf '%s\n' "$rest"; } > "$CONFIG" || fail "Không ghi được $CONFIG"
  chmod 600 "$CONFIG"
}

# Screen Sharing goes through SSH, so nothing more is opened on either Mac.
screen() {
  ssh -f -o ExitOnForwardFailure=yes -L 127.0.0.1:5999:127.0.0.1:5900 mini 'sleep 60' || fail "Chưa nối được Mac mini."
  /usr/bin/open vnc://$MINI_USER@127.0.0.1:5999
}

control() {
  export PATH="$HOME_TS/bin:$PATH"
  case "$1" in
    screen) screen; return ;;
    remove)
      drop_host
      launchctl bootout "$DOMAIN/$NAME" 2>/dev/null
      rm -f "$AGENT"
      echo "Đã gỡ. App AquaIntel vẫn dùng Mac mini như cũ."
      return ;;
    '') ;;
    *) fail "Không hiểu lệnh: $1" ;;
  esac
  [[ ! -e "$HOME/Library/LaunchAgents/com.aquastudio.aquaintel.phone.plist" ]] || fail "Máy này là Mac mini. Chạy file này trên MacBook."
  echo "1/3 Tailscale"
  running || install_tailscale
  echo "2/3 Đăng nhập Tailscale"
  if ! running; then
    echo "Đăng nhập ở trang vừa mở, đúng tài khoản đang dùng trên Mac mini. Script tự chạy tiếp khi xong."
    with_links tailscale up --hostname=macbook --accept-dns=false --shields-up || fail "Chưa đăng nhập được Tailscale. Chạy lại file này."
  fi
  echo "3/3 Nối thử Mac mini"
  add_host
  ssh -o BatchMode=yes mini 'echo "Đã vào $(hostname)"' || fail "Đã có Tailscale nhưng chưa vào được Mac mini. Kiểm tra đúng tài khoản Tailscale và Mac mini đang bật."
  echo; echo "XONG. Ở mạng nào cũng gõ được: ssh mini"
}

control "$@"; exit
