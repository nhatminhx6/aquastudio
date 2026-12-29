"""Single-user loopback UI for the existing collector."""
import argparse
import csv
import fcntl
import io
import json
import os
import re
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .__main__ import ROOT, group, FIELDS, cell
from .demand import known_names, report
from .ledger import ledger
from .stock import stock
from .radar import radar
from .fanpage import Fanpage
from .phone import Phone
from .listener import Watcher, listener, offer, unread
from .storage import erase_posts, storage
from .video import MAX_BODY, video
from .native import EmbeddedJob, group_names
from . import sync as dbsync
from . import favorites as starred
from .prices import quotes
from .fishprices import fish_quotes
from . import leads
from .refine import money, refine, tidy
from .places import areas
from .classification.context import aligned
from . import deep, learn
from .seek import seek
from .supply import Desk as SupplyDesk
from .classification import ClassificationStore, CATEGORIES, INTENTS, content_key, offer_category, market_categories

HOST = '127.0.0.1'
BASE = ROOT / 'data' / 'ui'
ICON_ASSETS = {
    '/favicon.ico': 'image/x-icon',
    '/favicon.svg': 'image/svg+xml',
    '/favicon-16x16.png': 'image/png',
    '/favicon-32x32.png': 'image/png',
    '/apple-touch-icon.png': 'image/png',
    '/android-chrome-192x192.png': 'image/png',
    '/android-chrome-512x512.png': 'image/png',
    '/maskable-icon-512x512.png': 'image/png',
    '/site.webmanifest': 'application/manifest+json',
}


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


def archives(root=None):
    """Use only local snapshots under data/, never paths from the client."""
    root = root or BASE.parent
    found = {}
    for pattern in ('*/imports/*/posts.json', 'ui/*/*/*/posts.json', 'ui/*/*/*/public/posts.json',
                    '*/comments/posts.json', '*/posts/posts.json',
                    '*/comments/public/posts.json', '*/posts/public/posts.json'):
        for path in root.glob(pattern):
            if not path.resolve().is_relative_to(root.resolve()):
                continue
            if not path.with_suffix('.csv').is_file():
                continue
            key = path.parent.relative_to(root).as_posix()
            found[key] = path.parent
    return dict(sorted(found.items(), key=lambda pair: (pair[1] / "posts.json").stat().st_mtime_ns, reverse=True))


def archive_rows(folder, root=None):
    rows = json.loads((folder / 'posts.json').read_text())
    evidence, offers, market = {}, {}, {}
    if folder.parent.name == 'imports':
        import hashlib
        for file in (root or BASE.parent).glob('*/price_evidence.csv'):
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
        if not row.get('offers'):
            row['offers'] = offers.get(row['url'], [])
        if row['url'] in market:
            row['intent'], row['product'] = market[row['url']]
        if not row.get('evidence'):
            row['evidence'] = evidence.get(row['url'], [])
    return rows


def observation_time(row, fallback):
    try:
        stamp = datetime.fromisoformat(row.get('collected_at') or '')
        if stamp.tzinfo:
            return (1, stamp.timestamp(), fallback)
    except (ValueError, TypeError, OverflowError):
        pass
    return (0, fallback / 1e9, fallback)


def saved_ns(folder):
    """Creation day of a snapshot. Its files are rewritten whenever a post is removed."""
    stat = folder.stat()
    return min(int(getattr(stat, 'st_birthtime', stat.st_mtime)*1e9), (folder/'posts.json').stat().st_mtime_ns)


def seen_at(row, saved):
    """When the app saw this copy. Old imports only know the day they were saved."""
    known, seconds, _ = observation_time(row, saved)
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(), None if known else 'day'


def dated(rows, saved):
    result = []
    for row in rows:
        seen, precision = seen_at(row, saved)
        result.append(dict(row, seen_at=seen, seen_precision=precision))
    return result


def merged_comments(observations):
    """Merge IDs; retain anonymous repeats within a snapshot, not across runs."""
    seen, result = set(), []
    anonymous = defaultdict(list)
    maximum = Counter()
    identified = Counter()
    available = False
    for row in observations:  # newest first
        comments = row.get('comments')
        if comments is None:
            continue
        available = True
        counts = Counter()
        current_anonymous = defaultdict(list)
        for comment in comments:
            cid = comment.get('id')
            signature = (comment.get('text'), comment.get('parent_comment_id'))
            counts[signature] += 1
            if cid:
                if cid in seen:
                    continue
                seen.add(cid)
                identified[signature] += 1
                result.append(comment)
            else:
                current_anonymous[signature].append(comment)
        maximum |= counts
        for signature, items in current_anonymous.items():
            if len(items) > len(anonymous[signature]):
                anonymous[signature] = items
    for signature, items in anonymous.items():
        result.extend(items[:max(0, maximum[signature]-identified[signature])])
    return result if available else None


def aggregate_excluded():
    path = BASE.parent / 'aggregate_excluded.json'
    return set(json.loads(path.read_text())) if path.exists() else set()


def aggregate_rows():
    """Build a current, deduplicated view; original snapshots stay unchanged."""
    grouped = {}
    mirrors, hidden = dbsync.remote_index(BASE.parent)
    excluded = aggregate_excluded() | hidden
    def observations_by_archive():
        for folder in archives().values():
            yield (folder/'posts.json').stat().st_mtime_ns, saved_ns(folder), map(tidy, archive_rows(folder))
        for key, stamp in mirrors.items():
            yield stamp, stamp, map(tidy, dbsync.remote_rows(BASE.parent,key))
    seen = defaultdict(list)
    for fallback, saved, rows in observations_by_archive():
        for row in rows:
            pid = str(row['id'])
            if pid not in excluded:
                grouped.setdefault(pid, []).append((observation_time(row, fallback), row))
                seen[pid].append(seen_at(row, saved))
    merged = []
    for pid, versions in grouped.items():
        versions.sort(key=lambda item: item[0], reverse=True)
        observations = [row for _, row in versions]
        row = dict(observations[0], id=pid)
        # Use the latest known value, including a real zero. Never add counters.
        for field in ('reactions','comment_count','shares','observed_commenters',
                      'images'):
            for item in observations:
                value = item.get(field)
                if value is not None and value != '' and value != []:
                    row[field] = value
                    break
        # An exact date wins. Otherwise "2 giờ" from the first scan beats "3 ngày" from a later one.
        dates = [r for r in observations if r.get('published_at')]
        best = next((r for r in dates if not r.get('published_precision')), dates[-1] if dates else {})
        row.update(published_at=best.get('published_at'), published_precision=best.get('published_precision'))
        row['seen_at'], row['seen_precision'] = min(seen[pid], key=lambda item: item[0])
        content = next((r for r in observations if r.get('text')), None)
        if content:
            row.update({k: content.get(k) for k in ('text','truncated','facts','raw_text')})
        if row.get('truncated'):
            prefix = (row.get('text') or '').rstrip().removesuffix('Xem thêm').removesuffix('xem thêm').rstrip(' .…')
            full = next((r for r in observations if r.get('text') and not r.get('truncated')
                         and prefix and r['text'].startswith(prefix)
                         and len(r['text']) > len(row.get('text') or '')), None)
            if full:
                row.update({k: full.get(k) for k in ('text','truncated','facts','raw_text')})
        row['comments'] = merged_comments(observations)
        # Preserve extracted evidence for unchanged text. Do not reuse an old
        # offer or intent when the actual post text has changed.
        same = [r for r in observations if r.get('text') == row.get('text')]
        for field in ('intent','product','candidate'):
            row[field] = next((r[field] for r in same if r.get(field)), None)
        # Different collection filters may extract different lines of an
        # unchanged price list. Keep them all, once per evidence line/price.
        offers, signals = {}, {}
        for item in same:
            for offer in item.get('offers') or []:
                key = (offer.get('Nguồn'), offer.get('Dòng ghi giá'), offer.get('Giá gốc'))
                offers.setdefault(key, offer)
            for event in item.get('signals') or []:
                key = (event.get('name'),event.get('kind'),event.get('text'),event.get('comment'),event.get('cid'))
                signals.setdefault(key, event)
        row['offers'] = list(offers.values())
        row['signals'] = list(signals.values())
        row['evidence'] = list(dict.fromkeys(
            e for item in same for e in item.get('evidence') or []))
        if not row['offers'] and any(r.get('offers') for r in observations):
            # A later unfiltered scan may contain an edited price. Extract it
            # from the current text rather than displaying the stale quote.
            row['offers'] = quotes(row, '', False)
            row['evidence'] = [o['Dòng ghi giá'] for o in row['offers']]
        if row['offers']:
            row['product'] = ', '.join(dict.fromkeys(o['Dòng'] for o in row['offers'] if o.get('Dòng'))) or row['product']
        merged.append((versions[0][0], row))
    merged.sort(key=lambda item: item[0], reverse=True)
    return [row for _, row in merged]


def aggregate_export(rows, kind):
    if kind == 'json':
        return json.dumps(rows, ensure_ascii=False, indent=2).encode('utf-8')
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    fields=FIELDS+('prices','ai_items','classification','market_categories')
    writer.writerow(fields)
    writer.writerows([cell(json.dumps(row.get(k),ensure_ascii=False) if isinstance(row.get(k),dict) else row.get(k)) for k in fields] for row in rows)
    return stream.getvalue().encode('utf-8-sig')


def classification_store():
    return ClassificationStore(BASE.parent/'classification.sqlite')


def group_areas():
    """Where a group is, by its name. Only a hint: people from other places post there too."""
    found = {slug: areas(*aligned(name)) for slug, name in group_names(BASE.parent).items()}
    return {slug: where[0] for slug, where in found.items() if len(where) == 1}


def classify_rows(rows):
    rows=classification_store().enrich([refine(row) for row in rows])
    answers=deep.Answers(BASE.parent/'deep.sqlite').all()
    lessons=learn.Lessons(BASE.parent/'learn.sqlite').read()
    nearby=group_areas()
    for row in rows:
        found=deep.answered(row,answers)
        if found and 'classification' in row:
            row['classification']=deep.fill_label(row['classification'],found)
        if 'classification' in row:
            row['classification']=learn.fill_label(row['classification'],row.get('text'),lessons)
        label=row.get('classification',{})
        row['market_categories']=market_categories(label)
        # Extract prices from all-mode scans once a fish entity is recognized.
        # Keep original seller units and evidence; do not turn equipment prices into fish prices.
        original=row.get('offers') or []
        extra=fish_quotes(row) if 'fish' in label.get('categories',[]) else []
        read={(o['Nguồn'],o['Dòng ghi giá']) for o in extra}
        # The same line filtered during a scan has no lot size, so the fuller reading replaces it.
        original=[o for o in original if not ((o.get('Ghi chú') or '').startswith('Tự lọc') and (o.get('Nguồn'),o.get('Dòng ghi giá')) in read)]
        offers={(o['Nguồn'],o['Dòng ghi giá'],o['Giá gốc'],o['Dòng'],o['Số lượng'],o['Size']):dict(o,category='fish') for o in extra}
        for offer in original:
            item=dict(offer)
            item['category']=offer_category(item)
            if item['category']=='fish' and 'fish' not in label.get('categories',[]):
                item['category']='unknown'
            offers.setdefault((item.get('Nguồn'),item.get('Dòng ghi giá'),item.get('Giá gốc')),item)
        row['offers']=list(offers.values())
        row.update(refine(row))
        group=re.search(r'/groups/([^/?#]+)',row.get('url') or '')
        row['group_area']=nearby.get(group[1],'') if group and not row['facts']['areas'] else ''
        # Fish offers already carry their own price, so the same amount is not listed twice.
        told={o.get('Giá số') for o in row['offers'] if o.get('Nguồn')=='Bài'}
        row['prices']=list(dict.fromkeys(money(p['value'])+('/'+p['per'] if p['per'] else '') for p in row['facts']['prices'] if p['value'] not in told))
        row['ai_items']=found['items'] if found else []
        if found and not row['prices'] and not row['offers'] and row['facts']['kind'] not in ('question','talk'):
            row['prices']=deep.item_prices(found)
            row.update(price_by_ai=bool(row['prices']),price_from='AI đọc' if row['prices'] else None)
        if not row['prices'] and not row['offers'] and row['facts']['kind']=='offer':
            row['prices']=learn.read_prices(row.get('text'),lessons)
            row.update(price_by_ai=bool(row['prices']),price_from='App tự học' if row['prices'] else None)
        row['classification_key']=content_key(row)
    return rows


def deep_runner():
    with RUNNERS_LOCK:
        return RUNNERS.setdefault(BASE.parent, deep.Runner(BASE.parent, lambda: classify_rows(aggregate_rows())))


RUNNERS, RUNNERS_LOCK = {}, threading.Lock()


def selected_rows(job,key):
    if key=='*': return aggregate_rows()
    if not key: return job.state()['rows']
    if key.startswith('mirror/'):
        return dbsync.remote_rows(BASE.parent,key)
    folder=archives().get(key)
    if not folder: raise ValueError('Không tìm thấy bản lưu.')
    return archive_rows(folder)


def bury(ids):
    """Remember deleted posts by ID only, so that no later scan or synced Mac brings them back."""
    path = BASE.parent / 'aggregate_excluded.json'
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(sorted(aggregate_excluded() | set(ids))))
    tmp.replace(path)


def favorites():
    return starred.read(BASE.parent)


def set_favorite(pid, on):
    return starred.change(BASE.parent, pid, on)


def heard_rows():
    """Everything the bell can listen to: Facebook posts and radar leads."""
    rows = aggregate_rows()
    if (BASE.parent/'radar.sqlite').is_file():
        rows += [dict(id='radar/'+r['id'], text=r['text'], url=r['url'],
                      published_at=r.get('published') or None, seen_at=r.get('observed'))
                 for r in radar(BASE.parent/'radar.sqlite', {'action':'list'})['rows']]
    return rows


def heard_stamp():
    path = BASE.parent/'radar.sqlite'
    return ([(k, (f/'posts.json').stat().st_mtime_ns) for k, f in archives().items()],
            dbsync.remote_index(BASE.parent)[0], path.stat().st_mtime_ns if path.is_file() else 0)


def known_groups(job):
    """Groups to read again: those of the schedule, else those with saved posts, latest first."""
    plan = (getattr(job, 'rec', None) or {}).get('schedule') or {}
    if plan.get('groups'):
        return plan['groups']
    latest = {}
    for path in BASE.glob('*/*/*/posts.json'):
        slug = path.parent.parent.name
        latest[slug] = max(latest.get(slug, 0), path.stat().st_mtime)
    return sorted(latest, key=latest.get, reverse=True)[:10]


def find_deals():
    book = BASE.parent/'cashbook.sqlite'
    products = stock(book, {'action':'list'})['products'] if book.is_file() else []
    return leads.deals(heard_rows(), products)


def deal_stamp():
    book = BASE.parent/'cashbook.sqlite'
    return heard_stamp(), book.stat().st_mtime_ns if book.is_file() else 0


def hear(rows):
    try:
        offer(BASE.parent/'listener.sqlite', rows)
    except sqlite3.Error as exc:
        # A busy alert store must never interrupt collection. The watcher retries saved posts.
        print('listener:', exc, file=sys.stderr, flush=True)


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
                                         ['id','url','text','reactions','comment_count','shares','observed_commenters','comments','truncated']})
                state['downloads'] = not state['active'] and all(
                    (folder / f'posts.{ext}').is_file() for ext in ('csv','json'))
            except sqlite3.OperationalError:
                pass
            finally:
                db.close()
        return state


def fish_names(job):
    """Suggest names from the cashbook first, then collected fish posts."""
    names = {}
    if (BASE.parent/'cashbook.sqlite').is_file():
        for row in ledger(BASE.parent/'cashbook.sqlite',{'action':'list'}):
            if row['category'] == 'Cá':
                names.setdefault(row['name'].casefold(),row['name'])
    rows = [r for r in classify_rows(selected_rows(job,'*')) if 'fish' in r['market_categories']]
    for label in known_names(rows).values():
        names.setdefault(label.casefold(),label)
    return list(names.values())[:200]


SUPPLY = {}


def supply_desk():
    """One desk for each data folder, since it keeps the shops that may not be stored."""
    return SUPPLY.setdefault(BASE.parent, SupplyDesk(BASE.parent, ROOT))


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
        if self.path in ICON_ASSETS:
            return self.reply((Path(__file__).with_name('icons') / self.path[1:]).read_bytes(),
                              ICON_ASSETS[self.path])
        job = self.server.job
        if self.path in ('/sync.js','/phone.js','/accounts.js','/ledger.js','/ledger.css','/stock.js','/stock.css','/workspace.css','/radar.js','/radar.css','/fanpage.js','/fanpage.css','/video.js','/video.css','/listener.js','/listener.css','/deals.js','/seek.js','/supply.js','/supply.css','/deep.js','/storage.js','/storage.css'):
            mime = 'text/javascript' if self.path.endswith('.js') else 'text/css'
            return self.reply(Path(__file__).with_name(self.path[1:]).read_bytes(), mime+'; charset=utf-8')
        if self.path == '/archives':
            mirrors,_ = dbsync.remote_index(BASE.parent)
            return self.reply([k for k, f in archives().items() if (f/'posts.json').stat().st_size > 2] + sorted(mirrors,key=mirrors.get,reverse=True))
        if self.path.startswith('/archive/'):
            kind, _, key = self.path[9:].partition('/')
            if (key == '*' or key.startswith('mirror/')) and kind in ('rows','csv','json'):
                if key != '*' and key not in dbsync.remote_index(BASE.parent)[0]:
                    return self.send_error(404)
                rows = classify_rows(selected_rows(job,key))
                if key != '*':
                    rows = dated(rows, dbsync.remote_index(BASE.parent)[0][key])
                return self.reply(rows) if kind == 'rows' else self.reply(
                    aggregate_export(rows, kind), 'application/octet-stream')
            folder = archives().get(key)
            if folder and kind == 'rows':
                return self.reply(dated(classify_rows(archive_rows(folder)), saved_ns(folder)))
            if folder and kind in ('csv','json'):
                return self.reply(aggregate_export(classify_rows(archive_rows(folder)),kind), 'application/octet-stream')
            return self.send_error(404)
        if self.path == '/native' and self.server.secret and self.headers.get('X-Aqua') == self.server.secret:
            return self.reply(job.poll())
        if self.path == '/state':
            state=job.state()
            state['rows']=classify_rows(state['rows'])
            return self.reply(dict(state, embedded=bool(self.server.secret),groupNames=group_names(BASE.parent),favorites=favorites(),syncStamp=dbsync.stamp(BASE.parent),
                                   unread=unread(BASE.parent/'listener.sqlite'), deals=leads.unread(BASE.parent/'leads.sqlite')))
        if self.path in ('/posts.csv','/posts.json') and job.output and not job.proc:
            file = job.output / self.path[1:]
            if file.is_file():
                return self.reply(aggregate_export(classify_rows(job.state()['rows']),self.path.rsplit('.',1)[1]), 'application/octet-stream')
        self.send_error(404)

    def do_POST(self):
        worker = self.path == '/native' and self.server.secret and self.headers.get('X-Aqua') == self.server.secret
        if (not self.valid() or (not worker and self.headers.get('Origin') != 'http://' + self.headers['Host'])
                or self.headers.get('Content-Type') != 'application/json'):
            return self.send_error(403)
        job = self.server.job
        try:
            size = int(self.headers.get('Content-Length',0))
            if not 0 < size <= (4000000 if worker else MAX_BODY if self.path == '/video' else 1000000 if self.path == '/storage' else 8192):
                raise ValueError('Yêu cầu không hợp lệ.')
            body = json.loads(self.rfile.read(size))
            if worker:
                job.batch(body)
                return self.reply(job.poll())
            if self.path == '/db-sync' and self.server.secret:
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu không hợp lệ.')
                return self.reply(self.server.sync_service.handle(body))
            if self.path == '/phone' and self.server.secret:
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu không hợp lệ.')
                return self.reply(self.server.phone.handle(body))
            if self.path == '/fanpage' and self.server.secret:
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu không hợp lệ.')
                return self.reply(self.server.fanpage.handle(body))
            if self.path == '/radar':
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu Radar không hợp lệ.')
                return self.reply(radar(BASE.parent/'radar.sqlite',body))
            if self.path == '/listener':
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu không hợp lệ.')
                return self.reply(listener(BASE.parent/'listener.sqlite',body,heard_rows))
            if self.path == '/deals':
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu không hợp lệ.')
                return self.reply(leads.handle(BASE.parent/'leads.sqlite',body,find_deals))
            if self.path == '/seek':
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu không hợp lệ.')
                if body.get('action') == 'scan':
                    if not self.server.secret:
                        raise ValueError('Mở AquaIntel.app để quét Facebook.')
                    job.sweep(body.get('urls'),body.get('days'))
                    return self.reply(dict(ok=True))
                return self.reply(dict(seek(BASE.parent/'seek.sqlite',body,aggregate_rows),groups=known_groups(job)))
            if self.path == '/supply':
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu không hợp lệ.')
                return self.reply(supply_desk().handle(body))
            if self.path == '/storage':
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu không hợp lệ.')
                return self.reply(storage(BASE.parent,job,body,lambda: classify_rows(aggregate_rows())))
            if self.path == '/deep':
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu không hợp lệ.')
                return self.reply(deep_runner().handle(body))
            if self.path == '/video':
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu video không hợp lệ.')
                if body.get('action') == 'names':
                    return self.reply(fish_names(job))
                return self.reply(video(BASE.parent/'video.sqlite',body))
            if self.path == '/ledger':
                if not isinstance(body,dict):
                    raise ValueError('Giao dịch không hợp lệ.')
                return self.reply(ledger(BASE.parent/'cashbook.sqlite',body))
            if self.path == '/stock':
                if not isinstance(body,dict):
                    raise ValueError('Yêu cầu không hợp lệ.')
                return self.reply(stock(BASE.parent/'cashbook.sqlite',body))
            if self.path == '/demand':
                rows=classify_rows(selected_rows(job,body['key']))
                rows=[dict(r,offers=[o for o in r.get('offers',[]) if o.get('category')=='fish'])
                      for r in rows if 'fish' in r['market_categories']]
                return self.reply(report(rows,body['keywords'],body['days']))
            if self.path == '/classification':
                row=next((r for r in selected_rows(job,body['key']) if str(r.get('id'))==str(body['id'])),None)
                if not row or content_key(row)!=body.get('content_hash'):
                    raise ValueError('Nội dung đã thay đổi. Tải lại bài.')
                store=classification_store()
                action=body.get('action','save')
                if action=='reset': label=store.reset(row)
                elif action=='ai':
                    from .classification.ai import classify_ai
                    label=store.save(row,classify_ai(row,body.get('api_key','')),'ai')
                elif action=='save': label=store.save(row,body['classification'])
                else: raise ValueError('Hành động không hợp lệ.')
                # A correction teaches the app at once. Labels that were only read again teach nothing new.
                deep_runner().study_soon()
                return self.reply(label)
            if self.path == '/favorite':
                return self.reply(dict(favorites=set_favorite(body['id'], body['on'])))
            if self.path == '/exclude':
                erase_posts(BASE.parent, job, body['ids'])
                return self.reply({'ok': True})
            if not self.server.secret:
                raise ValueError('Chưa kết nối bộ thu thập của AquaIntel.')
            if self.path == '/stop':
                job.stop()

            elif self.path == '/schedule':
                job.schedule(body)
            elif self.path in ('/start','/resume'):
                job.start(body, self.path == '/resume')
            else:
                return self.send_error(404)
        except (ValueError, TypeError, KeyError, OSError, sqlite3.Error, argparse.ArgumentTypeError) as e:
            return self.reply(dict(error=str(e)), code=400)
        state=job.state()
        state['rows']=classify_rows(state['rows'])
        self.reply(dict(state, embedded=True,syncStamp=dbsync.stamp(BASE.parent)))


def announce(port):
    """Let door.py send other Macs to this app, which also scans. The lock ends with the process, however it ends."""
    BASE.mkdir(parents=True, exist_ok=True)
    file = open(BASE/'app.port', 'a+')
    for _ in range(20):  # door.py holds the lock for an instant while it looks.
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            time.sleep(.05)
            continue
        file.truncate(0)
        file.write(str(port))
        file.flush()
        return file
    file.close()  # Another copy of the app is already open.
    return None


def announced():
    """The port of the open app, or None."""
    try:
        with open(BASE/'app.port') as file:
            try:
                fcntl.flock(file, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                return int(file.read() or 0) or None
    except (OSError, ValueError):
        pass
    return None


if __name__ == '__main__':
    os.umask(0o077)
    from . import remote
    if remote.config():  # The data is on the Mac mini. Nothing below may touch this Mac's old copy.
        remote.run(remote.config(), os.environ.get('AQUA_NATIVE_SECRET'), int(os.getenv('AQUA_UI_PORT','8766')))
        sys.exit()
    with ThreadingHTTPServer((HOST,int(os.getenv('AQUA_UI_PORT','8766'))),Handler) as server:
        server.secret = os.environ.get('AQUA_NATIVE_SECRET')
        threading.Thread(target=deep_runner().watch,args=(heard_stamp,),daemon=True).start()
        server.job = EmbeddedJob(BASE) if server.secret else Job()
        if server.secret:
            server.sync_service = dbsync.Service(BASE.parent)
            threading.Thread(target=server.sync_service.loop,daemon=True).start()
            server.job.on_rows = hear
            watcher = Watcher(BASE.parent/'listener.sqlite', heard_stamp, heard_rows)
            threading.Thread(target=watcher.loop,daemon=True).start()
            threading.Thread(target=leads.DealWatcher(BASE.parent/'leads.sqlite', deal_stamp, find_deals).loop,daemon=True).start()
            server.fanpage = Fanpage(BASE.parent/'fanpage.sqlite')
            threading.Thread(target=server.fanpage.loop,daemon=True).start()
            server.phone = Phone(BASE.parent, server.job)
            lock = announce(server.server_port)  # Kept open for as long as the app runs.
        print(f'AquaIntel  http://127.0.0.1:{server.server_port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            server.job.stop()
