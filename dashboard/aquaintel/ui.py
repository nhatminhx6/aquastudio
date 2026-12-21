"""Single-user loopback UI for the existing collector."""
import argparse
import csv
import json
import os
import signal
import sqlite3
import subprocess
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .__main__ import ROOT, group, Store
from .demand import report
from .ledger import ledger
from .radar import radar
from .native import EmbeddedJob

HOST = '127.0.0.1'
BASE = ROOT / 'data' / 'ui'


def command(options, folder):
    slug = group(options['url'])
    limit = int(options['limit'])
    if not 1 <= limit <= 100:
        raise ValueError('Chọn từ 1 đến 100 bài.')
    mode = options['mode']
    flags = {'public': ['--public'], 'login': ['--login'], 'saved': []}[mode]
    comments = options['comments'] is True
    output = folder / slug / ('comments' if comments else 'posts')
    if mode == 'public':
        output /= 'public'
    cmd = [sys.executable, '-m', 'aquaintel', 'collect', '--url', options['url'],
           '--output', str(folder), '--limit', str(limit), *flags]
    if comments:
        cmd.append('--comments')
    return cmd, output


def archives():
    """Use only local snapshots under data/, never paths from the client."""
    root = BASE.parent
    found = {}
    for pattern in ('*/imports/*/posts.json', 'ui/*/*/*/posts.json', 'ui/*/*/*/public/posts.json'):
        for path in root.glob(pattern):
            if not path.resolve().is_relative_to(root.resolve()):
                continue
            if not path.with_suffix('.csv').is_file():
                continue
            key = path.parent.relative_to(root).as_posix()
            found[key] = path.parent
    return dict(sorted(found.items(), key=lambda pair: (pair[1] / "posts.json").stat().st_mtime_ns, reverse=True))


def archive_rows(folder):
    rows = json.loads((folder / 'posts.json').read_text())
    evidence, offers, market = {}, {}, {}
    if folder.parent.name == 'imports':
        import hashlib
        for file in BASE.parent.glob('*/price_evidence.csv'):
            source = file.with_name('feed.json')
            if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != folder.name:
                continue
            with file.open(encoding='utf-8-sig', newline='') as stream:
                for item in csv.DictReader(stream):
                    evidence.setdefault(item['Link'], []).append(item['Dòng ghi giá'])
                    offers.setdefault(item['Link'], []).append({k: item.get(k,'') for k in
                        ('Dòng','Size','Giá gốc','Ghi chú','Nguồn','Dòng ghi giá')})
            labels = file.with_name('market.csv')
            if labels.is_file():
                with labels.open(encoding='utf-8-sig', newline='') as stream:
                    for item in csv.DictReader(stream):
                        market[item['Link']] = (item['Loại tin'], item['Dòng và size'])
    for row in rows:
        if row.get('offers'):
            continue
        row['offers'] = offers.get(row['url'], [])
        row['intent'], row['product'] = market.get(row['url'], (None, None))
        row['evidence'] = evidence.get(row['url'], [])
    return rows


class Job:
    def __init__(self):
        self.lock = threading.Lock()
        self.proc = None
        self.options = None
        self.folder = self.output = None
        self.message = 'Sẵn sàng'
        self.stopping = False

    def start(self, options, resume=False):
        with self.lock:
            if self.proc:
                raise ValueError('Đang có lượt thu thập.')
            if resume and not self.options:
                raise ValueError('Chưa có lượt để tiếp tục.')
            folder = self.folder if resume else BASE / uuid.uuid4().hex
            opts = self.options if resume else options
            cmd, output = command(opts, folder)
            if os.getenv('CODEX_SANDBOX_NETWORK_DISABLED') == '1':
                raise ValueError('Phiên này bị chặn mạng. Mở AquaIntel.command từ Finder trên máy Mac.')
            proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, start_new_session=True)
            self.proc, self.folder, self.output, self.options = proc, folder, output, opts
            self.stopping = False
            self.message = 'Đang mở Chromium…'
            threading.Thread(target=self.watch, args=(proc,), daemon=True).start()

    def watch(self, proc):
        last = ''
        for line in proc.stdout:
            line = line.strip()
            if line and not line.startswith('{'):
                last = line[:300]
                with self.lock:
                    if not self.stopping:
                        self.message = last
        proc.stdout.close()
        code = proc.wait()
        with self.lock:
            self.message = ('Đã dừng' if self.stopping else
                            ('Lỗi · ' + last if code else 'Đã kết thúc lượt thu thập'))
            self.proc = None

    def stop(self):
        with self.lock:
            if self.proc and self.proc.poll() is None:
                self.stopping = True
                self.message = 'Đang lưu dữ liệu…'
                self.proc.send_signal(signal.SIGINT)

    def state(self):
        with self.lock:
            folder = self.output
            preview = os.getenv('CODEX_SANDBOX_NETWORK_DISABLED') == '1'
            state = dict(active=bool(self.proc), preview=preview,
                         message='Chỉ xem dữ liệu đã lưu' if preview else self.message, options=self.options,
                         rows=[], downloads=False)
        if folder and (folder / 'checkpoint.sqlite').is_file():
            db = sqlite3.connect((folder / 'checkpoint.sqlite').as_uri()+'?mode=ro', uri=True)
            try:
                for payload, in db.execute('SELECT payload FROM posts ORDER BY rowid DESC'):
                    row = json.loads(payload)
                    state['rows'].append({k: row.get(k) for k in
                                         ['url','text','reactions','comment_count','shares','observed_commenters','comments','truncated']})
                state['downloads'] = not state['active'] and all(
                    (folder / f'posts.{ext}').is_file() for ext in ('csv','json'))
            except sqlite3.OperationalError:
                pass
            finally:
                db.close()
        return state


def exclude_posts(job, key, ids):
    if not isinstance(ids, list) or not ids or not all(isinstance(i,str) for i in ids):
        raise ValueError('Chọn bài cần xóa.')
    with job.lock:
        folder = archives().get(key)
        if not folder or not (folder / 'checkpoint.sqlite').is_file():
            raise ValueError('Không tìm thấy bản lưu.')
        if folder == job.output and (job.proc or getattr(job,'rec',{}).get('active')):
            raise ValueError('Dừng thu thập trước khi xóa bài.')
        store = Store(folder)
        try:
            visible = {str(r['id']) for r in json.loads((folder/'posts.json').read_text())}
            if visible != store.ids - store.excluded or not set(ids) <= visible:
                raise ValueError('Bản lưu đã thay đổi. Hãy tải lại.')
            with store.db:
                store.db.executemany('INSERT INTO excluded VALUES (?)', [(i,) for i in set(ids)])
                store.export()
            if folder == job.output and hasattr(job,'rec'):
                job.rec.pop('excluded', None)
                job.finish('Đã xóa bài khỏi bản lưu')
        finally:
            store.db.close()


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

    def valid(self):
        return self.headers.get('Host') == f'{HOST}:{self.server.server_port}'

    def do_GET(self):
        if not self.valid():
            return self.send_error(403)
        if self.path == '/':
            return self.reply(Path(__file__).with_name('ui.html').read_bytes(), 'text/html; charset=utf-8')
        job = self.server.job
        if self.path in ('/ledger.js','/ledger.css','/workspace.css','/radar.js','/radar.css'):
            mime = 'text/javascript' if self.path.endswith('.js') else 'text/css'
            return self.reply(Path(__file__).with_name(self.path[1:]).read_bytes(), mime+'; charset=utf-8')
        if self.path == '/archives':
            return self.reply(list(archives()))
        if self.path.startswith('/archive/'):
            kind, _, key = self.path[9:].partition('/')
            folder = archives().get(key)
            if folder and kind == 'rows':
                return self.reply(archive_rows(folder))
            if folder and kind in ('csv','json'):
                return self.reply((folder / ('posts.' + kind)).read_bytes(), 'application/octet-stream')
            return self.send_error(404)
        if self.path == '/native' and self.server.secret and self.headers.get('X-Aqua') == self.server.secret:
            return self.reply(job.poll())
        if self.path == '/state':
            return self.reply(dict(job.state(), embedded=bool(self.server.secret)))
        if self.path in ('/posts.csv','/posts.json') and job.output and not job.proc:
            file = job.output / self.path[1:]
            if file.is_file():
                return self.reply(file.read_bytes(), 'application/octet-stream')
        self.send_error(404)

    def do_POST(self):
        worker = self.path == '/native' and self.server.secret and self.headers.get('X-Aqua') == self.server.secret
        if (not self.valid() or (not worker and self.headers.get('Origin') != 'http://' + self.headers['Host'])
                or self.headers.get('Content-Type') != 'application/json'):
            return self.send_error(403)
        job = self.server.job
        try:
            size = int(self.headers.get('Content-Length',0))
            if not 0 < size <= (4000000 if worker else 8192):
                raise ValueError('Yêu cầu không hợp lệ.')
            body = json.loads(self.rfile.read(size))
            if worker:
                job.batch(body)
                return self.reply(job.poll())
            if self.path == '/radar':
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu Radar không hợp lệ.')
                return self.reply(radar(BASE.parent/'radar.sqlite',body))
            if self.path == '/ledger':
                if not isinstance(body,dict):
                    raise ValueError('Giao dịch không hợp lệ.')
                return self.reply(ledger(BASE.parent/'cashbook.sqlite',body))
            if self.path == '/demand':
                key=body['key']
                folders=archives()
                if key == '*':
                    selected=folders.values()
                elif key in folders:
                    selected=[folders[key]]
                elif not key:
                    selected=[]
                else:
                    raise ValueError('Không tìm thấy bản lưu.')
                rows=[row for folder in selected for row in archive_rows(folder)] if key else job.state()['rows']
                return self.reply(report(rows,body['keywords'],body['days']))
            if self.path == '/exclude':
                exclude_posts(job, body['key'], body['ids'])
                return self.reply({'ok': True})
            if not self.server.secret:
                raise ValueError('Chưa kết nối bộ thu thập của AquaIntel.')
            if self.path == '/stop':
                job.stop()

            elif self.path in ('/start','/resume'):
                job.start(body, self.path == '/resume')
            else:
                return self.send_error(404)
        except (ValueError, TypeError, KeyError, OSError, sqlite3.Error, argparse.ArgumentTypeError) as e:
            return self.reply(dict(error=str(e)), code=400)
        self.reply(dict(job.state(), embedded=True))


if __name__ == '__main__':
    os.umask(0o077)
    with ThreadingHTTPServer((HOST,int(os.getenv('AQUA_UI_PORT','8766'))),Handler) as server:
        server.secret = os.environ.get('AQUA_NATIVE_SECRET')
        server.job = EmbeddedJob(BASE) if server.secret else Job()
        print(f'AquaIntel  http://127.0.0.1:{server.server_port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            server.job.stop()
