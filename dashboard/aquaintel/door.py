"""The server on the Mac mini for the iPhone and for other Macs. Runs in the background, also while the AquaIntel app is closed.

It listens on this machine only. Tailscale Funnel gives it a fixed HTTPS address on the Internet, so every
request must carry the key. The iPhone uses the commands of phone.py. A Mac (remote.py) gets the whole
dashboard under /mac/, from the open app so that it can also steer the scan, else from a copy that cannot scan.

    python -m aquaintel.door install    start at every login, open the address, write the iPhone's settings
    python -m aquaintel.door new-key    refuse every phone built with the old key
    python -m aquaintel.door remove     close the address and stop
"""
import gzip
import hashlib
import json
import os
import plistlib
import secrets
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from http.client import HTTPConnection, HTTPException
from http.server import ThreadingHTTPServer
from pathlib import Path

from .__main__ import ROOT
from . import phone, sync
from .phone import Desk, Server

PORT = 8768
LARGEST = 64_000_000  # A first hand-over carries every scan of that Mac.
PRIVATE = ('/native', '/phone', '/db-sync')  # Settings and the scanner of the Mac mini itself.
NAME = 'com.aquastudio.aquaintel.phone'
TARGET = f'http://127.0.0.1:{PORT}'
TAILSCALE = ('/usr/local/bin/tailscale', '/opt/homebrew/bin/tailscale', '/Applications/Tailscale.app/Contents/MacOS/Tailscale')


class Away:
    """This process never scans. The app's own scan is found in ui/embedded.json, see storage.scanning."""
    proc = output = None

    def __init__(self):
        self.lock = threading.RLock()


def key(root, new=False):
    file = root/'door.json'
    if new or not file.is_file():
        root.mkdir(parents=True, exist_ok=True)
        tmp = file.with_suffix('.tmp')
        tmp.unlink(missing_ok=True)
        with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as out:
            json.dump(dict(key=secrets.token_urlsafe(32)), out)
        tmp.replace(file)
    return json.loads(file.read_text())['key']


class Handler(phone.Handler):
    timeout = 60

    def do_GET(self):
        if not self.allowed():
            return self.reply(dict(error='Sai khóa.'), 401)
        self.forward() if self.path.startswith('/mac/') else self.reply(dict(error='Không có lệnh này.'), 404)

    def do_POST(self):
        if not self.path.startswith('/mac/') and self.path != '/sync':
            return super().do_POST()
        if not self.allowed():
            return self.reply(dict(error='Sai khóa.'), 401)
        try:
            size = int(self.headers.get('Content-Length', 0))
        except ValueError:
            size = 0
        if not 0 < size <= LARGEST:
            return self.reply(dict(error='Yêu cầu không hợp lệ.'), 400)
        body = self.rfile.read(size)
        if self.path != '/sync':
            return self.forward(body)
        try:
            answer = sync.exchange(self.server.phone.root, json.loads(body))
        except (ValueError, KeyError, TypeError, AttributeError, OSError, sqlite3.Error) as e:
            return self.reply(dict(error=str(e)), 400)
        self.packed(200, 'application/json', sync.encode(answer).encode())

    def forward(self, body=None):
        from . import ui
        path = self.path.removeprefix('/mac')
        if path in PRIVATE:
            return self.reply(dict(error='Chỉ dùng được ngay trên Mac mini.'), 404)
        app, own = ui.announced(), self.server.web.server_port
        for port in filter(None, (app, own)):
            web = HTTPConnection('127.0.0.1', port, timeout=110)
            try:
                web.connect()
            except OSError:
                continue  # The app closed just now.
            try:
                web.request(self.command, path, body, {} if body is None else
                            {'Origin': f'http://127.0.0.1:{port}', 'Content-Type': 'application/json'})
                answer = web.getresponse()
                return self.packed(answer.status, answer.getheader('Content-Type') or '', answer.read())
            except (OSError, HTTPException):
                # It may have done the work, so nothing is sent a second time.
                return self.reply(dict(error='AquaIntel trên Mac mini không trả lời. Tải lại để xem kết quả.'), 502)
            finally:
                web.close()
        self.reply(dict(error='AquaIntel trên Mac mini không trả lời.'), 502)

    def packed(self, status, mime, data):
        """Small over a slow line, and nothing at all when the other side already has it."""
        tag = '"'+hashlib.sha256(data).hexdigest()[:32]+'"' if self.command == 'GET' and status == 200 else None
        same = tag and self.headers.get('If-None-Match') == tag
        zipped = not same and len(data) > 1000 and 'gzip' in (self.headers.get('Accept-Encoding') or '')
        if zipped:
            data = gzip.compress(data, 5)
        self.send_response(304 if same else status)
        if tag:
            self.send_header('ETag', tag)
        if not same:
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(data)))
        if zipped:
            self.send_header('Content-Encoding', 'gzip')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        if not same:
            self.wfile.write(data)


class Door(Server):
    done = None

    def weekly(self):
        """Search for wholesalers every week, through the door itself so that it runs in the app when that is open."""
        from . import supply, ui
        self.done = threading.Event()

        def start():
            web = HTTPConnection('127.0.0.1', self.server_port, timeout=120)
            try:
                web.request('POST', '/mac/supply', '{"action":"run"}', {'Authorization': 'Bearer '+self.token})
                answer = web.getresponse()
                if answer.status != 200:
                    raise OSError(f'không bắt đầu được, mã {answer.status}')
            finally:
                web.close()
        threading.Thread(target=supply.watch, args=(ui.supply_desk(), start, self.done), daemon=True).start()

    def server_close(self):
        if self.done:
            self.done.set()
        self.web.shutdown()
        self.web.server_close()
        super().server_close()


def dashboard():
    """The same pages as in the app, for when the app is closed. Without a secret it cannot scan."""
    from . import ui
    web = ThreadingHTTPServer(('127.0.0.1', 0), ui.Handler)
    web.daemon_threads = True
    web.secret, web.job = None, ui.Job()
    threading.Thread(target=web.serve_forever, args=(.1,), daemon=True).start()
    return web


def server(root, port=PORT):
    made = Door(('127.0.0.1', port), Handler)
    made.phone, made.token, made.web = Desk(root, Away()), key(root), dashboard()
    return made


def check_store(root, home):
    """The sync hub may have been installed with another data folder. The phone must not show the wrong one."""
    pointer = home/'Library/Application Support/AquaIntelHub/database-path'
    if pointer.is_file() and Path(pointer.read_text().strip()).resolve() != root.resolve():
        raise SystemExit(f'Bộ đồng bộ đang dùng kho {pointer.read_text().strip()}, khác với {root}. Chưa cài gì. '
                         'Chạy lại file này từ dự án chứa kho đó.')


def agent(home):
    return home/'Library/LaunchAgents'/(NAME+'.plist')


def spec(root, python):
    # caffeinate -s keeps a plugged-in Mac awake for as long as the server runs.
    return dict(Label=NAME, ProgramArguments=['/usr/bin/caffeinate', '-s', str(python), '-m', 'aquaintel.door', 'run'],
                WorkingDirectory=str(ROOT), RunAtLoad=True, KeepAlive=True, ThrottleInterval=15,
                StandardOutPath=str(root/'door.log'), StandardErrorPath=str(root/'door.log'))


def stop():
    subprocess.run(['/bin/launchctl', 'bootout', f'gui/{os.getuid()}/{NAME}'], capture_output=True)


def start(root, home):
    file, domain = agent(home), f'gui/{os.getuid()}'
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(plistlib.dumps(spec(root, sys.executable)))
    stop()
    subprocess.run(['/bin/launchctl', 'enable', f'{domain}/{NAME}'], check=True)
    for wait in (1, 2, 4, 0):  # launchd needs a moment to let go of the old copy.
        if not subprocess.run(['/bin/launchctl', 'bootstrap', domain, str(file)], capture_output=True).returncode:
            break
        time.sleep(wait)
    for _ in range(30):
        if answers(key(root)):
            return
        time.sleep(1)
    raise SystemExit(f'Máy chủ chưa chạy được. Xem {root/"door.log"}')


def answers(token, port=PORT):
    web = HTTPConnection('127.0.0.1', port, timeout=5)
    try:
        web.request('POST', '/hello', '{}', {'Authorization': 'Bearer '+token})
        return web.getresponse().status == 200
    except OSError:
        return False
    finally:
        web.close()


def tailscale(*args, **options):
    tool = shutil.which('tailscale') or next((t for t in TAILSCALE if os.access(t, os.X_OK)), None)
    if not tool:
        raise SystemExit('Chưa có Tailscale. Cài từ https://tailscale.com/download/mac, đăng nhập rồi chạy lại file này.')
    return subprocess.run([tool, *args], env=dict(os.environ, TAILSCALE_BE_CLI='1'), text=True, **options)


def others(status):
    """What already uses the public port, apart from this server."""
    return [h.get('Proxy') or 'dịch vụ khác' for name, site in (status.get('Web') or {}).items() if name.endswith(':443')
            for h in (site.get('Handlers') or {}).values() if h.get('Proxy') != TARGET]


def publish():
    """Open the fixed address and return its name."""
    state = tailscale('status', '--json', capture_output=True)
    known = json.loads(state.stdout) if not state.returncode and state.stdout.strip() else {}
    if known.get('BackendState') != 'Running':
        raise SystemExit('Tailscale chưa đăng nhập hoặc đang tắt. Mở Tailscale, đăng nhập rồi chạy lại file này.')
    host = known['Self']['DNSName'].rstrip('.')
    if not host:
        raise SystemExit('Tailscale chưa cấp tên cho máy này. Bật MagicDNS trong trang quản trị Tailscale rồi chạy lại.')
    served = tailscale('serve', 'status', '--json', capture_output=True)
    taken = others(json.loads(served.stdout)) if not served.returncode and served.stdout.strip() else []
    if taken:
        raise SystemExit(f'Cổng 443 của Tailscale đang dùng cho {taken[0]}. Chưa đổi gì ở đó.')
    print('Đang mở địa chỉ cố định. Nếu Tailscale hiện một link thì mở link đó và đồng ý bật Funnel.', flush=True)
    if tailscale('funnel', '--bg', '--https=443', TARGET).returncode:
        raise SystemExit('Tailscale chưa mở được Funnel. Làm theo dòng báo ở trên rồi chạy lại file này.')
    return host


def settings(host, token, folder):
    """The address and the key for the next build of the iPhone app. Git ignores this file."""
    file = folder/'Server.xcconfig'
    tmp = folder/'Server.xcconfig.tmp'
    tmp.unlink(missing_ok=True)
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as out:
        out.write(f'// Do dashboard/aquaintel/door.py ghi. Có khóa truy cập, đừng gửi cho người khác.\nAQUA_HOST = {host}\nAQUA_KEY = {token}\n')
    tmp.replace(file)
    return file


def main(action):
    root, home = ROOT/'data', Path.home()
    if action == 'run':
        with server(root) as door:
            door.weekly()
            door.serve_forever()
    elif action in ('install', 'new-key'):
        check_store(root, home)
        if action == 'new-key':
            key(root, new=True)
        start(root, home)
        print('Máy chủ cho iPhone và MacBook đang chạy nền, tự bật lại khi đăng nhập máy này.', flush=True)
        host = publish()
        file = settings(host, key(root), ROOT.parent/'ios')
        print(f'Địa chỉ: https://{host}\nCấu hình cho app iPhone: {file}\n'
              'Nếu build app ở máy khác, chép file này vào thư mục ios của dự án bên đó (AirDrop), rồi build lại app.\n'
              'MacBook: cũng chép file đó vào thư mục ios, rồi mở dashboard/macos/client.command.\n'
              'Địa chỉ mới có thể cần khoảng 10 phút mới gọi được từ mạng ngoài.')
    elif action == 'remove':
        if tailscale('funnel', '--https=443', 'off').returncode:
            print('Chưa đóng được địa chỉ trên Tailscale. Kiểm tra bằng: tailscale funnel status')
        stop()
        agent(home).unlink(missing_ok=True)
        print('Đã tắt máy chủ iPhone. Dữ liệu còn nguyên.')
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    os.umask(0o077)
    main(sys.argv[1] if len(sys.argv) > 1 else '')
