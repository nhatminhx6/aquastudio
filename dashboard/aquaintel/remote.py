"""AquaIntel on a Mac that keeps no data of its own. Everything is read from and written to the Mac mini.

The app still opens a page on this machine. Each request goes on to door.py on the Mac mini, with the key, which
the page itself never sees. This Mac does not scan. Its old data folder is left as it was and is not read.

    python -m aquaintel.remote connect    hand over what is not on the Mac mini yet, then work on the Mac mini
    python -m aquaintel.remote leave      go back to this Mac's own data
"""
from collections import OrderedDict
from http.client import HTTPException, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import gzip
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import sys
import threading
import time

from .__main__ import ROOT

HOST = '127.0.0.1'
FILE = ROOT/'.aquaintel'/'mini.json'
LARGEST = 4_000_000
IDLE = 20  # Seconds a connection may rest before it is no longer trusted.


class Away(Exception):
    """The Mac mini did not answer. Nothing is known about what it did."""


def config(file=None):
    file = file or FILE
    return json.loads(file.read_text()) if file.is_file() else None


class Finder:
    """The addresses of a host. Some VPNs leave macOS unable to look up any name, while the DNS servers still answer
    when asked directly. A wrong answer does no harm: the certificate must still match the name."""
    KEEP, PATIENCE = 1800, 2

    def __init__(self):
        self.lock, self.known = threading.Lock(), {}

    def system(self, host):
        found = []

        def look():
            try:
                found.extend(a[4][0] for a in socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM))
            except OSError:
                pass
        thread = threading.Thread(target=look, daemon=True)  # It can hang for 30 seconds.
        thread.start()
        thread.join(self.PATIENCE)
        return list(found)

    def direct(self, host):
        for server in ((), ('@1.1.1.1',), ('@8.8.8.8',)):  # First the servers of this network.
            try:
                said = subprocess.run(['/usr/bin/dig', *server, '+short', '+time=2', '+tries=1', host, 'A'],
                                      capture_output=True, text=True, timeout=8).stdout
            except (OSError, subprocess.TimeoutExpired):
                continue
            if found := re.findall(r'^\d+(?:\.\d+){3}$', said, re.M):
                return found
        return []

    def addresses(self, host):
        with self.lock:
            at, found = self.known.get(host, (0, []))
            if not found or time.monotonic()-at > self.KEEP:
                found = self.system(host) or self.direct(host) or found
                self.known[host] = time.monotonic(), found
            return found

    def dial(self, host, port, timeout):
        error = OSError('Không tìm được địa chỉ của '+host)
        for address in self.addresses(host):
            try:
                sock = socket.create_connection((address, port), 8)
                sock.settimeout(timeout)
                return sock
            except OSError as e:
                error = e
        with self.lock:
            self.known.pop(host, None)
        raise error


class Connection(HTTPSConnection):
    finder = Finder()

    def connect(self):
        sock = self.finder.dial(self.host, self.port, self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


class Mini:
    def __init__(self, host, key, connect=None):
        self.host, self.key = host, key
        context = None if connect else ssl.create_default_context()
        self.connect = connect or (lambda: Connection(host, timeout=120, context=context))
        self.lock, self.idle = threading.Lock(), []
        self.kept = OrderedDict()  # Large answers, sent again only after they change.

    def exchange(self, web, method, path, body, headers):
        web.request(method, path, body, headers)
        answer = web.getresponse()
        data = answer.read()
        if answer.getheader('Content-Encoding') == 'gzip':
            data = gzip.decompress(data)
        if not answer.will_close:
            with self.lock:
                self.idle.append((time.monotonic(), web))
        return answer.status, answer.getheader('Content-Type') or '', data, answer.getheader('ETag')

    def rested(self):
        with self.lock:
            while self.idle:
                at, web = self.idle.pop()
                if time.monotonic()-at < IDLE:
                    return web
                web.close()

    def ask(self, method, path, body=None):
        """Status, type and content. Only a read may be sent twice."""
        headers = {'Authorization': 'Bearer '+self.key, 'Accept-Encoding': 'gzip'}
        if body is not None:
            headers['Content-Type'] = 'application/json'
        with self.lock:
            known = self.kept.get(path) if method == 'GET' else None
        if known:
            headers['If-None-Match'] = known[0]
        web = self.rested() if method == 'GET' else None
        try:
            try:
                status, mime, data, tag = self.exchange(web or self.connect(), method, path, body, headers)
            except (OSError, HTTPException):
                if not web:
                    raise
                status, mime, data, tag = self.exchange(self.connect(), method, path, body, headers)
        except (OSError, HTTPException) as e:
            raise Away('Không gọi được Mac mini. Kiểm tra mạng ở máy này, và Mac mini đang bật, có mạng.'
                       + (' Chưa chắc thay đổi vừa rồi đã lưu, hãy xem lại.' if method == 'POST' else '')) from e
        if status == 304 and known:
            return 200, known[1], known[2]
        if status in (502, 503, 504) and not mime.startswith('application/json'):
            raise Away('Mac mini có mạng nhưng máy chủ AquaIntel chưa chạy.')
        if status == 200 and tag:
            with self.lock:
                self.kept[path] = tag, mime, data
                self.kept.move_to_end(path)
                while len(self.kept) > 40:
                    self.kept.popitem(last=False)
        return status, mime, data

    def call(self, path, body):
        """A command of the door itself."""
        status, _, data = self.ask('POST', path, json.dumps(body, ensure_ascii=False).encode())
        try:
            answer = json.loads(data)
        except ValueError:
            answer = {}
        if status == 401:
            raise ValueError('Mac mini không nhận khóa này. Chép lại Server.xcconfig từ Mac mini.')
        if status == 404:
            raise ValueError('Máy chủ trên Mac mini đang chạy bản cũ. Cập nhật rồi mở lại iphone_server.command bên đó.')
        if status != 200 or 'error' in answer:
            raise ValueError(answer.get('error') or 'Mac mini không xử lý được yêu cầu.')
        return answer


PAGE = '''<!doctype html><html lang="vi"><meta charset="utf-8"><meta http-equiv="refresh" content="10"><title>AquaIntel</title>
<style>body{font:16px -apple-system,sans-serif;max-width:32em;margin:20vh auto;padding:0 24px;color-scheme:light dark}</style>
<h1>Chưa nối được Mac mini</h1><p>%s</p><p>Dữ liệu nằm trên Mac mini. Trang này tự thử lại sau 10 giây.</p></html>'''


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, content, mime='application/json', code=200):
        if not isinstance(content, bytes):
            content = json.dumps(content).encode()
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(content)

    def native(self):
        return self.path == '/native' and self.server.secret and self.headers.get('X-Aqua') == self.server.secret

    def valid(self):
        return self.headers.get('Host') == f'{HOST}:{self.server.server_port}'

    def forward(self, body=None):
        try:
            status, mime, data = self.server.mini.ask(self.command, '/mac'+self.path, body)
            if status == 401:
                raise Away('Mac mini không nhận khóa của máy này. Chép lại Server.xcconfig rồi mở lại client.command.')
            if status == 404 and self.path == '/':
                raise Away('Máy chủ trên Mac mini đang chạy bản cũ. Cập nhật rồi mở lại iphone_server.command bên đó.')
        except Away as e:
            if self.path == '/':
                return self.reply((PAGE % e).encode(), 'text/html; charset=utf-8', 502)
            return self.reply(dict(error=str(e)), code=502)
        self.reply(data, mime, status)

    def do_GET(self):
        if not self.valid():
            return self.send_error(403)
        if self.native():
            return self.reply({})  # Never a group to scan.
        self.forward()

    def do_POST(self):
        try:
            size = int(self.headers.get('Content-Length', 0))
        except ValueError:
            size = 0
        if not 0 < size <= LARGEST:
            return self.reply(dict(error='Yêu cầu không hợp lệ.'), code=400)
        body = self.rfile.read(size)  # Read before any answer, or the connection breaks off instead.
        if self.valid() and self.native():
            return self.reply({})
        if (not self.valid() or self.headers.get('Origin') != 'http://'+self.headers['Host']
                or self.headers.get('Content-Type') != 'application/json'):
            return self.send_error(403)
        if self.path == '/db-sync':  # This Mac has nothing to synchronise any more.
            return self.reply(dict(role='mini', host=self.server.mini.host, conflicts=[]))
        if self.path == '/phone':
            return self.send_error(404)
        self.forward(body)


def server(mini, secret, port=0):
    made = ThreadingHTTPServer((HOST, port), Handler)
    made.mini, made.secret = mini, secret
    return made


def run(settings, secret, port):
    with server(Mini(settings['host'], settings['key']), secret, port) as made:
        print(f'AquaIntel  http://{HOST}:{made.server_port}', flush=True)
        try:
            made.serve_forever()
        except KeyboardInterrupt:
            pass


def read_settings(file):
    """The file that door.py writes on the Mac mini. In it // starts a comment."""
    if not file.is_file():
        raise SystemExit(f'Chưa có {file}. Mở iphone_server.command trên Mac mini rồi chép file Server.xcconfig sang đây (AirDrop).')
    found = dict(re.findall(r'^(AQUA_HOST|AQUA_KEY) *= *(\S+) *$', file.read_text(), re.M))
    host, key = found.get('AQUA_HOST', ''), found.get('AQUA_KEY', '')
    if not re.fullmatch(r'[A-Za-z0-9.-]+', host) or not re.fullmatch(r'[\w-]{20,}', key):
        raise SystemExit(f'{file} không đủ địa chỉ và khóa. Chép lại từ Mac mini.')
    return dict(host=host, key=key)


def hand_over(root, mini):
    """Give the Mac mini what only this Mac has. Nothing here is deleted."""
    from . import sync
    if not (root/'sync.sqlite').is_file():
        if any((root/n).exists() for n in ('ui', 'cashbook.sqlite')):
            raise ValueError('Máy này có dữ liệu nhưng chưa từng đồng bộ với Mac mini. Đồng bộ một lần trong app trước, để không bỏ sót.')
        return None
    if sync.status(root)['role'] != 'client':
        raise ValueError('Máy này chưa được đặt là máy con trong tab Đồng bộ, nên chưa chắc dữ liệu đã có trên Mac mini.')
    sync.replicate(root, lambda request: mini.call('/sync', request))
    left = sync.status(root)
    if left['conflicts']:
        raise ValueError(f"Còn {len(left['conflicts'])} mục hai máy sửa khác nhau. Mở app, vào Đồng bộ để chọn bản cần giữ, rồi chạy lại file này.")
    return left['sent'], left['received']


def app_open():
    return not subprocess.run(['/usr/bin/pgrep', '-f', r'AquaIntel\.app/Contents/MacOS/AquaIntel|-m aquaintel\.ui'],
                              capture_output=True).returncode


def write(settings, file):
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_suffix('.tmp')
    tmp.unlink(missing_ok=True)
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as out:
        json.dump(settings, out)
    tmp.replace(file)


def main(action):
    from . import door
    if action not in ('connect', 'leave'):
        raise SystemExit(__doc__)
    if door.agent(Path.home()).is_file():
        raise SystemExit('Máy này đang là máy chủ. Chỉ chạy file này trên MacBook.')
    if app_open():
        raise SystemExit('AquaIntel đang mở. Thoát app rồi chạy lại file này.')
    if action == 'leave':
        FILE.unlink(missing_ok=True)
        raise SystemExit('Máy này dùng lại kho dữ liệu riêng. Mở AquaIntel rồi đồng bộ để nhận phần mới từ Mac mini.')
    settings = read_settings(ROOT.parent/'ios'/'Server.xcconfig')
    mini = Mini(**settings)
    try:
        mini.call('/hello', {})
        print('Đã gọi được Mac mini. Đang gửi nốt phần chỉ có trên máy này…', flush=True)
        moved = hand_over(ROOT/'data', mini)
    except (Away, ValueError) as e:
        raise SystemExit(f'{e}\nChưa đổi gì, máy này vẫn dùng kho dữ liệu riêng.') from None
    write(settings, FILE)
    if moved:
        print(f'Đã gửi {moved[0]} mục, nhận {moved[1]} mục.')
    print('Xong. Từ giờ AquaIntel trên máy này đọc và ghi thẳng vào Mac mini. Kho cũ trong dashboard/data được giữ nguyên.')


if __name__ == '__main__':
    os.umask(0o077)
    main(sys.argv[1] if len(sys.argv) > 1 else '')
