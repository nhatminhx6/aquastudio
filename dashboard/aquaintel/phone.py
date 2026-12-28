"""The door for the iPhone app: look at saved posts and manage them. It has no command to collect.

Off until switched on in the Mac app. It answers over TLS with its own certificate, which the phone checks
against the fingerprint in the pairing code, and only for requests that carry the code's token.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address, ip_network
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import sqlite3
import ssl
import subprocess
import sys
import threading
from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from .classification import KINDS
from .ledger import ledger
from .native import group_names
from .prices import fold
from .refine import money
from .stock import stock
from .storage import erase_posts, storage

PORT = 8767
ORDER = ('want', 'offer', 'question', 'talk')  # The first match wins, as in ui.html.
VPN = ip_network('100.64.0.0/10')  # Tailscale and similar private networks.


def nearby(address):
    ip = ip_address(address)
    return ip.is_private or ip in VPN


def run(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=20, check=True).stdout.strip()


def computer():
    """Its name, and every address a phone could reach it by. The .local name survives a new IP."""
    try:
        name, local = run('/usr/sbin/scutil', '--get', 'ComputerName'), run('/usr/sbin/scutil', '--get', 'LocalHostName')
    except (OSError, subprocess.SubprocessError):
        name = local = socket.gethostname().removesuffix('.local')
    found = re.findall(r'^\s+inet (\S+)', run('/sbin/ifconfig'), re.M)
    return name, [local+'.local'] + [a for a in found if nearby(a) and not ip_address(a).is_loopback
                                     and not ip_address(a).is_link_local]


def kind(row):
    intents = row['classification'].get('intents') or []
    return next((k for k in ORDER if set(KINDS[k]) & set(intents)), 'unsure')


def slug(row):
    found = re.search(r'/groups/([^/?#]+)', row.get('url') or '')
    return found[1] if found else ''


def moment(row):
    return row.get('published_at') or row.get('seen_at') or ''


def recent(row, days):
    try:
        when = datetime.fromisoformat(moment(row))
    except ValueError:
        return False
    return (when if when.tzinfo else when.astimezone()) >= datetime.now(timezone.utc)-timedelta(days=days)


def blank(row):
    """Nothing to show: the scan saved the post without words, pictures or comments."""
    return not ((row.get('text') or '').strip() or row.get('images') or any(c.get('text') for c in row.get('comments') or []))


def read_from(row):
    """What the Mac read from the post. The prices are the ones its own table shows."""
    facts = row.get('facts') or {}
    offers = [o['Giá gốc'] for o in row.get('offers') or [] if o.get('Nguồn') == 'Bài' and o.get('Giá gốc')]
    return dict(
        prices=list(dict.fromkeys(offers+(row.get('prices') or []))), priceByAI=bool(row.get('price_by_ai')),
        priceHidden='hidden_price' in facts.get('issues', []),
        sizes=[f"{s['l']}×{s['w']}×{s['h']} cm" for s in facts.get('sizes') or []],
        places=facts.get('places') or [p for p in [facts.get('region')] if p], phones=facts.get('phones') or [],
        items=[dict(name=i['name'], note=', '.join(t for t in (i.get('size'), i.get('condition')) if t),
                    price=money(i['price'])+('/'+i['unit'] if i.get('unit') else '') if i.get('price') else '')
               for i in row.get('ai_items') or []])


def area_keys(row):
    """Every choice in the area menu that finds this post, as in ui.html: a province also finds its districts,
    "-" the posts that name no place, "~Tỉnh" those of them in a group of that province."""
    areas = (row.get('facts') or {}).get('areas') or []
    if areas:
        return {a.split('/')[0] for a in areas} | set(areas)
    return {'-'} | ({'~'+row['group_area']} if row.get('group_area') else set())


def area_menu(counts):
    """Provinces with the most posts first. Those without districts share the group that has no name of its own."""
    option = lambda key, name: dict(id=key, name=name, count=counts[key])
    numbered = lambda key: [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', fold(key))]
    named = sorted((k for k in counts if k[0] not in '-~' and '/' not in k), key=lambda k: (-counts[k], fold(k)))
    inside = {p: sorted((k for k in counts if k.startswith(p+'/')), key=numbered) for p in named}
    menu = [dict(name=p, options=[option(p, 'Cả '+p), *(option(k, k.split('/')[1]) for k in inside[p])]) for p in named if inside[p]]
    menu += [dict(name='Tỉnh khác', options=[option(p, p) for p in named if not inside[p]]),
             dict(name='Bài không ghi khu vực', options=[option(k, 'Trong nhóm '+k[1:] if k[0] == '~' else 'Tất cả') for k in sorted(k for k in counts if k[0] in '-~')])]
    return [m for m in menu if m['options']]


def posts(rows, names, starred, body):
    words = [w.strip().casefold() for w in str(body.get('query') or '').split(',') if w.strip()]
    category, group, days, wanted, area = (body.get(k) for k in ('category', 'group', 'days', 'kind', 'area'))
    offset, limit = body.get('offset', 0), body.get('limit', 30)
    if type(offset) is not int or type(limit) is not int or offset < 0 or not 1 <= limit <= 100 or (days is not None and type(days) is not int):
        raise ValueError('Yêu cầu không hợp lệ.')
    starred = set(starred)
    shown = [r for r in rows if not blank(r) or str(r['id']) in starred]
    groups = Counter(map(slug, shown))
    found, counts, categories, areas = [], {}, Counter(), Counter()
    for row in shown:
        if (group and slug(row) != group
                or body.get('favorite') and str(row['id']) not in starred or days and not recent(row, days)):
            continue
        if words:
            text = ' '.join([str(row['id']), row.get('text') or '', *(e['name'] for e in row['classification'].get('entities') or []),
                             *((c.get('text') or '') for c in row.get('comments') or [])]).casefold()
            if not any(w in text for w in words):
                continue
        # Each count shows what its own button would give, with the other filters as they are.
        product, purpose = not category or category in row['market_categories'], not wanted or kind(row) == wanted
        keys = area_keys(row)
        here = not area or area in keys
        if product and here:
            counts[kind(row)] = counts.get(kind(row), 0)+1
        if purpose and here:
            categories.update(set(row['market_categories']))
        if product and purpose:
            areas.update(keys)
            if here:
                found.append(row)
    found.sort(key=moment, reverse=True)
    return dict(total=len(found), counts=counts, categories=categories, areas=area_menu(areas), blank=len(rows)-len(shown), groups=[dict(id=g, name=names.get(g) or 'Nhóm '+g, count=n)
                                                         for g, n in groups.most_common() if g], rows=[dict(
        id=str(r['id']), url=r.get('url') or '', text=r.get('text') or '', group=names.get(slug(r)) or slug(r),
        kind=kind(r), categories=r['market_categories'], favorite=str(r['id']) in starred,
        published=r.get('published_at'), approximate=bool(r.get('published_precision')), seen=r.get('seen_at'),
        reactions=r.get('reactions'), commentCount=r.get('comment_count'),
        comments=[c.get('text') or '' for c in r.get('comments') or [] if c.get('text')],
        pictures=bool(r.get('images')), **read_from(r),
    ) for r in found[offset:offset+limit]])


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def log_message(self, *args):
        pass

    def reply(self, content, code=200):
        content = json.dumps(content, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(content)

    def allowed(self):
        given = (self.headers.get('Authorization') or '').encode()
        return nearby(self.client_address[0]) and hmac.compare_digest(given, b'Bearer '+self.server.token.encode())

    def do_POST(self):
        phone = self.server.phone
        if not self.allowed():
            return self.reply(dict(error='Mã ghép nối không còn đúng. Quét lại mã trên Mac.'), 401)
        try:
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 1000000:
                raise ValueError('Yêu cầu không hợp lệ.')
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError('Yêu cầu không hợp lệ.')
            answer = phone.answer(self.path, body)
        except (ValueError, TypeError, KeyError, OSError, sqlite3.Error) as e:
            return self.reply(dict(error=str(e)), 400)
        self.reply(answer) if answer is not None else self.reply(dict(error='Không có lệnh này.'), 404)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], OSError):  # Dropped connections and failed handshakes are routine.
            super().handle_error(request, client_address)


class Desk:
    """Answers what a phone asks, whichever door it came through."""
    def __init__(self, root, job):
        self.root, self.job = root, job
        self.reading = threading.Lock()
        self.cache = (None, [])

    def stamp(self):
        from . import ui
        files = [self.root/n for n in ('aggregate_excluded.json', 'classification.sqlite', 'learn.sqlite')]
        mirrors, hidden = ui.dbsync.remote_index(self.root)
        answers = self.root/'deep.sqlite'  # Grows while the AI reads.
        return ([(k, (f/'posts.json').stat().st_mtime_ns) for k, f in ui.archives().items()]
                + [('deep', answers.stat().st_mtime_ns if answers.is_file() else 0)], mirrors, hidden,
                [f.stat().st_mtime_ns if f.is_file() else 0 for f in files])

    def rows(self):
        from . import ui
        with self.reading:
            if self.cache[0] is None or self.cache[0] != self.stamp():
                before = self.stamp()
                rows = ui.classify_rows(ui.aggregate_rows())
                after = self.stamp()  # Labelling writes its own file. Posts that changed meanwhile are read again.
                self.cache = (after if before[:3] == after[:3] else None, rows)
            return self.cache[1]

    def answer(self, path, body):
        from . import ui
        if path == '/hello':  # Lets the phone find which address answers before it asks for real work.
            return dict(ok=True)
        if path == '/storage':
            return dict(storage(self.root, self.job, body, self.rows), groupNames=group_names(self.root)) \
                if body.get('action', 'list') != 'check' else storage(self.root, self.job, body, self.rows)
        if path == '/posts':
            return posts(self.rows(), group_names(self.root), ui.favorites(), body)
        if path in ('/cash', '/stock'):  # The same book and the same rules as on the Mac.
            request = dict(body, action=body.get('action', 'list'))
            file = self.root/'cashbook.sqlite'
            return stock(file, request) if path == '/stock' else dict(rows=ledger(file, request))
        if path == '/favorite':
            ui.set_favorite(body['id'], body['on'])
            return dict(ok=True)
        if path == '/delete':
            erase_posts(self.root, self.job, body['ids'])
            return dict(ok=True)
        return None


class Phone(Desk):
    def __init__(self, root, job, port=PORT):
        super().__init__(root, job)
        self.port, self.lock = port, threading.Lock()
        self.server = None
        self.error = ''
        self.file, self.pem = root/'phone.json', root/'phone.pem'
        with self.lock:
            if self.config().get('on'):
                self.open()

    def config(self):
        return json.loads(self.file.read_text()) if self.file.is_file() else {}

    def save(self, **values):
        tmp = self.file.with_suffix('.tmp')
        tmp.unlink(missing_ok=True)
        with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as out:
            json.dump(self.config() | values, out)
        tmp.replace(self.file)

    def certificate(self):
        if not self.pem.is_file():
            key, cert = self.root/'phone.key.tmp', self.root/'phone.cert.tmp'
            try:
                os.close(os.open(key, os.O_WRONLY | os.O_CREAT, 0o600))  # The key is private from its first byte.
                run('/usr/bin/openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-sha256', '-days', '3650',
                    '-subj', '/CN=AquaIntel', '-keyout', str(key), '-out', str(cert))
                with open(key, 'a') as out:
                    out.write(cert.read_text())
                key.replace(self.pem)
            finally:
                key.unlink(missing_ok=True)
                cert.unlink(missing_ok=True)
        text = self.pem.read_text()
        return hashlib.sha256(ssl.PEM_cert_to_DER_cert(text[text.index('-----BEGIN CERTIFICATE'):])).hexdigest()

    def open(self):
        self.error = ''
        try:
            self.certificate()
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(self.pem)
            server = Server(('0.0.0.0', self.port), Handler)
            # The handshake waits for the request's own thread, so a silent client cannot block the others.
            server.socket = context.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
        except (OSError, subprocess.SubprocessError, ValueError) as e:
            self.error = 'Chưa mở được cổng cho iPhone. '+str(e)
            return
        server.phone, server.token = self, self.config()['token']
        self.server = server
        threading.Thread(target=server.serve_forever, daemon=True).start()

    def close(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def handle(self, body):
        """Settings, asked by the Mac app only."""
        action = body.get('action')
        with self.lock:
            if action in ('on', 'reset'):
                self.close()
                keep = None if action == 'reset' else self.config().get('token')
                self.save(on=True, token=keep or secrets.token_urlsafe(32))
                self.open()
            elif action == 'off':
                self.close()
                self.save(on=False)
                self.error = ''
            elif action != 'status':
                raise ValueError('Lệnh không hợp lệ.')
            if not self.server:
                return dict(on=False, error=self.error)
            name, hosts = computer()
            return dict(on=True, error='', name=name, hosts=hosts, link='aquaintel://pair?'+urlencode(dict(
                h=','.join(hosts), p=self.server.server_port, t=self.server.token, c=self.certificate(), n=name)))
