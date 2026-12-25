"""Facebook Page assistant over the official Graph API.

Drafts replies from the seller's own catalog. Sends only after a click, or by
itself when auto mode is on and the rules are sure. The token stays in
data/fanpage.sqlite, is never returned to the UI and is not part of sync. Only products and
shop details are shared, so that two Macs never answer the same customer.
"""
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import os
import re
import sqlite3
import threading
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from .prices import fold
from .radar import NoRedirect

GRAPH = 'https://graph.facebook.com/v27.0/'
MODES = ('off', 'draft', 'auto')
OPEN = ('draft', 'handoff', 'failed')
HOURLY_CAP = 40
POLL_SECONDS = 20
WINDOW = {'message': timedelta(hours=24), 'comment': timedelta(days=7)}

PHONE = re.compile(r'(?<!\d)(?:\+?84|0)(?:[ .-]?\d){9}(?!\d)')
# Checked in order. Anything here needs the seller, whatever else was asked.
HANDOFF = (
    ('Khiếu nại', r'\b(?:lua dao|khieu nai|hoan tien|doi tra|chet|benh|giao sai|giao thieu|that vong|bao hanh)\b',
     'Dạ em rất tiếc về chuyện này ạ. Anh/chị gửi giúp em hình hoặc video để em kiểm tra và xử lý ngay nhé.'),
    ('Muốn gặp người bán', r'\b(?:gap (?:nguoi|chu|nhan vien)|nguoi that|noi chuyen voi (?:nguoi|chu))\b',
     'Dạ em đây ạ. Anh/chị cần em hỗ trợ gì ạ?'),
    ('Mặc cả / giá sỉ', r'\b(?:bot|giam gia|giam (?:cho|chut|xiu|ti)|re hon|gia si|lay si|mua si|ban si|mac qua|dat qua|fix)\b',
     'Dạ anh/chị lấy số lượng bao nhiêu để em xem giá tốt nhất cho mình ạ?'),
    ('Chốt đơn', r'\b(?:chot|dat (?:hang|coc|mua)|chuyen khoan|stk|so tai khoan|(?:lay|mua|dat|de|cho (?:em|minh|anh|chi|toi|e|a|c)) \d+)\b',
     'Dạ anh/chị cho em xin tên, số điện thoại, địa chỉ nhận và số lượng để em kiểm tra hàng rồi chốt đơn nhé.'),
    ('Hỏi kỹ thuật / thời gian', r'\b(?:nuoi chung|cach nuoi|nuoi sao|nuoi the nao|an gi|nhiet do|do ph|bi nam|nam trang|thuoc|bo an|de khong|sinh san|cham soc|bao lau|khi nao|bao gio|may gio)\b',
     ''),
)
PRICE = re.compile(r'\b(?:gia(?! dinh)|bao nhieu|bn|nhieu tien|ib|inbox)\b')
STOCK = re.compile(r'\b(?:con (?:hang|ca|size|khong|ko|k|hong)|co (?:san|hang|ban)|het (?:hang|chua)|co .{1,40} (?:khong|ko|k|hong))\b')
SHIP = re.compile(r'\b(?:ship|freeship|giao hang|gui (?:xe|hang|di))\b')
PLACE = re.compile(r'\b(?:dia chi|o dau|shop o|cho nao)\b')
RANGE = re.compile(r'\b(?:bang gia|(?:nhung |co )(?:ca|loai|dong) (?:gi|nao)|menu|shop ban gi)\b')
GREET = re.compile(r'(?:(?:da|em|e)\s)?(?:hi|hello|helo|alo|xin chao|chao|shop|ad)(?:\s(?:shop|ad|ban|em|anh|chi|oi|a|e)){0,3}')
THANKS = re.compile(r'(?:ok|oke|okie|cam on|thanks|thank|da|vang|uh|um|roi)(?:\s\w+){0,3}')
ASK = 'Dạ anh/chị đang hỏi loại cá nào và size bao nhiêu ạ?'


class GraphError(ValueError):
    def __init__(self, message, code=0):
        super().__init__(message)
        self.code = code


class Unconfirmed(ValueError):
    """The request may have reached Facebook. Never retry it automatically."""


def now():
    return datetime.now(timezone.utc)


def parsed(value):
    return datetime.fromisoformat(value).astimezone(timezone.utc)


def graph(path, token='', params=None, body=None):
    headers = {'Accept': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if body is not None:
        headers['Content-Type'] = 'application/json'
    url = GRAPH + path + ('?' + urlencode(params) if params else '')
    request = Request(url, None if body is None else json.dumps(body).encode(), headers)
    # Errors below never include the URL: it can hold the app secret.
    try:
        with build_opener(NoRedirect()).open(request, timeout=20) as response:
            return json.load(response)
    except HTTPError as exc:
        try:
            error = json.load(exc)['error']
            code, detail = int(error.get('code', 0)), str(error.get('message', ''))[:200]
        except (ValueError, KeyError, TypeError, AttributeError):
            code, detail = 0, f'HTTP {exc.code}'
        if body is not None and exc.code >= 500:
            raise Unconfirmed('Facebook lỗi giữa chừng, chưa rõ tin đã gửi hay chưa.') from None
        if code == 190:
            detail = 'Token hết hạn hoặc bị thu hồi. Kết nối lại Page.'
        elif code in (10, 200, 230):
            detail = 'Facebook chưa cấp đủ quyền: ' + detail
        raise GraphError(f'Facebook ({code}): {detail}', code) from None
    except (URLError, TimeoutError, OSError, ValueError):
        if body is not None:
            raise Unconfirmed('Mất kết nối khi gửi, chưa rõ tin đã gửi hay chưa.') from None
        raise GraphError('Không kết nối được Facebook. Kiểm tra mạng.') from None


def money(value):
    return f'{value:,}'.replace(',', '.') + 'đ'


def find_products(text, products):
    value = fold(text)
    return [p for p in products
            if any(re.search(r'(?<!\w)' + re.escape(fold(alias.strip())) + r'(?!\w)', value)
                   for alias in [p['name'], *p['aliases'].split(',')] if alias.strip())]


def describe(product):
    label = product['name'] + (f" size {product['size']}" if product['size'] else '')
    if not product['stock']:
        return f'{label}: đang tạm hết hàng'
    price = money(product['price']) + '/' + product['unit'] if product['price'] else 'em kiểm tra giá rồi báo mình'
    return f'{label}: {price}, còn hàng' + (f" ({product['note']})" if product['note'] else '')


def compose(text, products, shop, context=(), asked=False):
    """Return (reply, reason). reason '' means safe to send without review.

    reply None means nothing to answer. context runs from newest to oldest.
    """
    value = re.sub(r'\s+', ' ', re.sub(r'[^\w\s.+-]', ' ', fold(text))).strip(' .')
    if not value:
        return '', 'Không có chữ (ảnh, sticker hoặc file)'
    if PHONE.search(text):
        return dict((r, t) for r, _, t in HANDOFF)['Chốt đơn'], 'Khách để lại số điện thoại'
    for reason, pattern, reply in HANDOFF:
        if re.search(pattern, value):
            return reply, reason
    wants_goods = bool(PRICE.search(value) or STOCK.search(value))
    wants_ship, wants_place = bool(SHIP.search(value)), bool(PLACE.search(value))
    # "phí ship bao nhiêu" asks for the shipping fee, not a fish price.
    if wants_ship and re.search(r'\bship\b.{0,20}\b(?:bao nhieu|bn|gia)\b|\b(?:gia|phi) ship\b', value):
        wants_goods = bool(find_products(text, products))
    goods = find_products(text, products)
    lines, reason = [], ''
    if RANGE.search(value) and not goods:
        offers = [p for p in products if p['stock']]
        if not offers:
            return '', 'Bảng hàng đang trống'
        lines += ['Dạ shop đang có:'] + ['• ' + describe(p) for p in offers[:12]]
        wants_goods = False
        if any(not p['price'] for p in offers[:12]):
            reason = 'Có hàng chưa nhập giá'
    elif goods and not (wants_goods or wants_ship or wants_place) and len(value.split()) > 6:
        return '', 'Chưa hiểu câu hỏi'
    elif goods or wants_goods:
        if not goods:
            goods = next((found for item in context if (found := find_products(item, products))), [])
        if not goods:
            if len(value.split()) > 4 or asked:
                return ASK, 'Không thấy loại cá này trong bảng hàng'
            lines.append(ASK)
        else:
            lines += ['Dạ báo giá mình ạ:'] + ['• ' + describe(p) for p in goods[:8]]
            if any(p['stock'] and not p['price'] for p in goods[:8]):
                reason = 'Có hàng chưa nhập giá'
    if wants_ship:
        lines.append(shop['ship'] or 'Dạ anh/chị ở khu vực nào để em xem phí ship ạ?')
        reason = reason or ('' if shop['ship'] else 'Chưa nhập thông tin ship')
    if wants_place:
        lines.append(shop['address'] and 'Địa chỉ shop: ' + shop['address'])
        reason = reason or ('' if shop['address'] else 'Chưa nhập địa chỉ')
    lines = [line for line in lines if line]
    if not lines:
        if wants_place:
            return '', reason
        if GREET.fullmatch(value):
            return 'Dạ em chào anh/chị. Mình đang tìm loại cá nào, size bao nhiêu ạ?', ''
        if THANKS.fullmatch(value):
            return None, 'Không cần trả lời'
        return '', 'Chưa hiểu câu hỏi'
    if goods and any(p['stock'] for p in goods):
        lines.append('Anh/chị cần size nào và số lượng bao nhiêu ạ?')
    return '\n'.join(lines), reason


def short(value, limit, label):
    if not isinstance(value, str) or len(value.strip()) > limit:
        raise ValueError(f'{label} tối đa {limit} ký tự.')
    return value.strip()


class Fanpage:
    def __init__(self, path, call=graph):
        self.path, self.call = path, call
        self.ticking = threading.Lock()
        self.wake = threading.Event()
        self.pause_until = now()
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
        with self.db() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, aliases TEXT,
                size TEXT, price INTEGER, unit TEXT, stock INTEGER, note TEXT);
            CREATE TABLE IF NOT EXISTS people (page TEXT, id TEXT, name TEXT, tester INTEGER DEFAULT 0,
                paused INTEGER DEFAULT 0, greeted TEXT DEFAULT '', PRIMARY KEY(page,id));
            CREATE TABLE IF NOT EXISTS items (page TEXT, id TEXT, kind TEXT, person TEXT, text TEXT, context TEXT,
                created TEXT, link TEXT, state TEXT, reason TEXT, draft TEXT, sent_text TEXT DEFAULT '',
                reply_id TEXT DEFAULT '', sent_at TEXT DEFAULT '', PRIMARY KEY(page,id));''')
            # A crash mid-send leaves the outcome unknown. Do not send twice.
            db.execute("UPDATE items SET state='unknown', reason='App tắt khi đang gửi. Kiểm tra trên Page.' WHERE state='sending'")

    def db(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row

        class Session:
            def __enter__(self):
                return db

            def __exit__(self, kind, *_):
                with closing(db):
                    db.rollback() if kind else db.commit()
        return Session()

    # Settings -----------------------------------------------------------
    def config(self, db):
        base = dict(page='', name='', token='', mode='draft', only_testers='1', since='', auto_since='',
                    ship='', address='', error='', checked='')
        return base | {r['name']: r['value'] for r in db.execute('SELECT * FROM settings')}

    def put(self, db, **values):
        db.executemany('INSERT OR REPLACE INTO settings VALUES (?,?)', values.items())

    def connect(self, body):
        token = short(body.get('token', ''), 1000, 'Token')
        app, secret = short(body.get('app_id', ''), 40, 'App ID'), short(body.get('app_secret', ''), 100, 'App Secret')
        if not re.fullmatch(r'[\x21-\x7e]{20,}', token):
            raise ValueError('Dán access token từ Meta for Developers.')
        if bool(app) != bool(secret):
            raise ValueError('Nhập cả App ID và App Secret, hoặc để trống cả hai.')
        if app:
            token = self.call('oauth/access_token', params=dict(grant_type='fb_exchange_token', client_id=app,
                              client_secret=secret, fb_exchange_token=token))['access_token']
        try:
            pages = self.call('me/accounts', token, dict(fields='id,name,access_token', limit=100))['data']
        except GraphError as exc:
            if exc.code != 100:
                raise
            # A Page token has no accounts edge. "category" exists on Pages only.
            me = self.call('me', token, dict(fields='id,name,category'))
            pages = [dict(id=me['id'], name=me['name'], access_token=token)]
        if not pages:
            raise ValueError('Token này không thấy Page nào. Khi cấp quyền, chọn đúng Page anh quản trị.')
        chosen = [p for p in pages if p['id'] == body.get('page_id')] or (pages if len(pages) == 1 else [])
        if not chosen:
            return [dict(id=p['id'], name=p['name']) for p in pages]
        page = chosen[0]
        if not page.get('access_token'):
            raise ValueError('Tài khoản này chưa có quyền lấy token của Page.')
        with self.db() as db:
            old = self.config(db)
            since = old['since'] if old['page'] == page['id'] else now().isoformat()
            # Every connection starts safe, including a swap to the official Page.
            self.put(db, page=page['id'], name=page['name'], token=page['access_token'], since=since,
                     mode='draft', only_testers='1', auto_since='', error='', checked='')
        self.wake.set()
        return None

    # Reading ------------------------------------------------------------
    def tick(self):
        if not self.ticking.acquire(blocking=False):
            return
        try:
            with self.db() as db:
                cfg = self.config(db)
            if not cfg['token'] or cfg['mode'] == 'off' or now() < self.pause_until:
                return
            errors, dead = [], False
            for label, read in (('Tin nhắn', self.read_messages), ('Bình luận', self.read_comments)):
                try:
                    read(cfg)
                except GraphError as exc:
                    errors.append(f'{label}: {exc}')
                    dead = dead or exc.code == 190
                    if exc.code in (4, 17, 32, 613, 80001, 80006):
                        self.pause_until = now() + timedelta(minutes=10)
                        errors[-1] += ' Bot nghỉ 10 phút.'
                        break
                    if dead:
                        break
            with self.db() as db:
                if self.config(db)['page'] == cfg['page']:
                    self.put(db, error=' '.join(errors), checked=now().isoformat())
                    if dead:
                        self.put(db, mode='off')
                old = (now()-timedelta(days=30)).isoformat()
                db.execute('DELETE FROM items WHERE created<?', (old,))
            self.send_ready(cfg['page'])
        finally:
            self.ticking.release()

    def person(self, db, page, ident, name):
        db.execute('''INSERT INTO people(page,id,name) VALUES (?,?,?)
                   ON CONFLICT(page,id) DO UPDATE SET name=excluded.name''', (page, ident, name or 'Khách'))
        return db.execute('SELECT * FROM people WHERE page=? AND id=?', (page, ident)).fetchone()

    def read_messages(self, cfg):
        page = cfg['page']
        threads = self.call(page + '/conversations', cfg['token'], dict(
            platform='messenger', limit=25,
            fields='id,updated_time,link,messages.limit(20){id,message,from,created_time}')).get('data', [])
        since = max(parsed(cfg['since']), now()-WINDOW['message'])
        for thread in threads:
            messages = sorted((m for m in thread.get('messages', {}).get('data', []) if m.get('from', {}).get('id')),
                              key=lambda m: parsed(m['created_time']))
            customer = next((m['from'] for m in reversed(messages) if m['from']['id'] != page), None)
            if not customer:
                continue
            with self.db() as db:
                if self.config(db)['page'] != page:
                    return
                person = self.person(db, page, customer['id'], customer.get('name'))
                last = max((i for i, m in enumerate(messages) if m['from']['id'] == page), default=-1)
                if last >= 0 and parsed(messages[last]['created_time']) >= since:
                    # Read our own sends fresh: a click may have just sent one.
                    ours = db.execute('''SELECT 1 FROM items WHERE page=? AND person=? AND
                        (reply_id=? OR (sent_text<>'' AND sent_text=?)) LIMIT 1''',
                        (page, customer['id'], messages[last]['id'], (messages[last].get('message') or '').strip())).fetchone()
                    db.execute('''UPDATE items SET state='answered', reason='Anh đã trả lời trên Page'
                        WHERE page=? AND person=? AND kind='message' AND state IN ('draft','handoff','failed') AND created<=?''',
                        (page, customer['id'], parsed(messages[last]['created_time']).isoformat()))
                    seen = db.execute('SELECT value FROM settings WHERE name=?', ('human:'+customer['id'],)).fetchone()
                    if not ours and (not seen or seen['value'] != messages[last]['id']):
                        # Pause once per manual reply, so "resume" is not undone next poll.
                        self.put(db, **{'human:'+customer['id']: messages[last]['id']})
                        db.execute('UPDATE people SET paused=1 WHERE page=? AND id=?', (page, customer['id']))
                fresh = [m for m in messages[last+1:] if parsed(m['created_time']) >= since]
                if not fresh:
                    continue
                newest = fresh[-1]
                if db.execute('SELECT 1 FROM items WHERE page=? AND id=?', (page, newest['id'])).fetchone():
                    continue
                db.execute('''UPDATE items SET state='replaced', reason='Khách nhắn thêm'
                    WHERE page=? AND person=? AND kind='message' AND state IN ('draft','handoff','failed')''', (page, customer['id']))
                text = '\n'.join(m.get('message') or '[Ảnh / file]' for m in fresh)
                spoken = '\n'.join(m.get('message') or '' for m in fresh)
                if not all(m.get('message') for m in fresh):
                    spoken = ''
                context = [m.get('message') or '' for m in reversed(messages[:last+1]) if m['from']['id'] != page]
                asked = last >= 0 and ASK in (messages[last].get('message') or '')
                link = thread.get('link') or ''
                self.queue(db, cfg, 'message', newest['id'], person, text, spoken, context, asked, newest['created_time'],
                           'https://www.facebook.com' + link if link.startswith('/') else link)

    def read_comments(self, cfg):
        page = cfg['page']
        posts = self.call(page + '/feed', cfg['token'], dict(limit=10, fields=(
            'id,message,permalink_url,comments.filter(stream).order(reverse_chronological).limit(50)'
            '{id,message,from,created_time,permalink_url,parent{id}}'))).get('data', [])
        since = max(parsed(cfg['since']), now()-WINDOW['comment'])
        for post in posts:
            comments = post.get('comments', {}).get('data', [])
            def root(comment):
                return comment.get('parent', {}).get('id') or comment['id']
            mine = [(root(c), parsed(c['created_time'])) for c in comments if c.get('from', {}).get('id') == page]
            for comment in reversed(comments):
                author, created = comment.get('from') or {}, parsed(comment['created_time'])
                if created < since or author.get('id') in (None, page):
                    continue
                with self.db() as db:
                    if self.config(db)['page'] != page:
                        return
                    if any(r == root(comment) and when > created for r, when in mine):
                        db.execute('''UPDATE items SET state='answered', reason='Anh đã trả lời trên Page'
                            WHERE page=? AND id=? AND state IN ('draft','handoff','failed')''', (page, comment['id']))
                        continue
                    if db.execute('SELECT 1 FROM items WHERE page=? AND id=?', (page, comment['id'])).fetchone():
                        continue
                    person = self.person(db, page, author['id'], author.get('name'))
                    self.queue(db, cfg, 'comment', comment['id'], person, comment.get('message') or '[Ảnh / sticker]',
                               comment.get('message') or '', [post.get('message') or ''], False,
                               comment['created_time'], comment.get('permalink_url') or post.get('permalink_url') or '')

    def queue(self, db, cfg, kind, ident, person, text, spoken, context, asked, created, link):
        live = self.config(db)
        products = [dict(r) for r in db.execute('SELECT * FROM products')]
        reply, reason = compose(spoken, products, live, context, asked)
        created = parsed(created).isoformat()
        greeted = person['greeted'] and parsed(person['greeted']) > now()-timedelta(hours=24)
        if reply is None or (kind == 'comment' and not reply and reason in ('Chưa hiểu câu hỏi', 'Không có chữ (ảnh, sticker hoặc file)')):
            state = 'skipped'
        elif reason:
            state = 'handoff'
        elif person['paused']:
            state, reason = 'draft', 'Anh đang tự trả lời khách này'
        elif live['mode'] != 'auto' or not live['auto_since'] or created < live['auto_since']:
            state = 'draft'
        elif live['only_testers'] == '1' and not person['tester']:
            state, reason = 'draft', 'Không phải người thử'
        elif kind == 'comment' and greeted:
            state, reason = 'draft', 'Đã nhắn khách này trong 24 giờ'
        else:
            state = 'ready'
        if reply and not greeted:
            reply = f"Em là trợ lý tự động của {live['name']}. Cần gặp người bán, mình nhắn \"gặp chủ shop\" nhé.\n" + reply
        db.execute('INSERT OR IGNORE INTO items(page,id,kind,person,text,context,created,link,state,reason,draft) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                   (cfg['page'], ident, kind, person['id'], text[:4000], (context[0] if kind == 'comment' else '')[:300],
                    created, link if link.startswith('https://') else '', state, reason, reply or ''))

    # Sending ------------------------------------------------------------
    def send_ready(self, page):
        with self.db() as db:
            rows = db.execute("SELECT id,draft FROM items WHERE page=? AND state='ready' ORDER BY created", (page,)).fetchall()
        for row in rows:
            with self.db() as db:
                cfg = self.config(db)
                hour = (now()-timedelta(hours=1)).isoformat()
                count = db.execute('SELECT count(*) FROM items WHERE sent_at>?', (hour,)).fetchone()[0]
                hold = ('Đã tắt tự gửi' if cfg['mode'] != 'auto' or cfg['page'] != page
                        else f'Đủ {HOURLY_CAP} tin trong một giờ' if count >= HOURLY_CAP else '')
                if hold:
                    db.execute("UPDATE items SET state='draft', reason=? WHERE page=? AND id=? AND state='ready'", (hold, page, row['id']))
                    continue
            try:
                self.send(page, row['id'], row['draft'], ('ready',))
            except ValueError:
                pass  # send() stored the outcome for the queue.

    def send(self, page, ident, text, allowed=OPEN):
        text = short(text, 1900, 'Câu trả lời')
        if not text:
            raise ValueError('Nhập câu trả lời trước khi gửi.')
        with self.db() as db:
            cfg = self.config(db)
            if not cfg['token'] or cfg['page'] != page:
                raise ValueError('Tin này thuộc Page khác. Kết nối lại Page đó để gửi.')
            row = db.execute('SELECT * FROM items WHERE page=? AND id=?', (page, ident)).fetchone()
            if not row or row['state'] not in allowed:
                raise ValueError('Tin này đã được xử lý. Tải lại danh sách.')
            if now()-parsed(row['created']) > WINDOW[row['kind']]:
                db.execute("UPDATE items SET state='expired', reason='Quá hạn trả lời của Facebook' WHERE page=? AND id=?", (page, ident))
                raise_late = True
            else:
                raise_late = False
                # Claim before the network call, so two clicks cannot send twice.
                if not db.execute("UPDATE items SET state='sending', sent_text=?, sent_at=? WHERE page=? AND id=? AND state=?",
                                  (text, now().isoformat(), page, ident, row['state'])).rowcount:
                    raise ValueError('Tin này đang được gửi.')
        if raise_late:
            raise ValueError('Đã quá hạn trả lời của Facebook. Mở Page để nhắn tay.')
        target = {'comment_id': ident} if row['kind'] == 'comment' else {'id': row['person']}
        try:
            result = self.call(page + '/messages', cfg['token'],
                               body=dict(recipient=target, messaging_type='RESPONSE', message=dict(text=text)))
        except Unconfirmed as exc:
            self.finish(page, ident, 'unknown', f'{exc} Kiểm tra trên Page.')
            raise
        except Exception as exc:
            with self.db() as db:
                db.execute("UPDATE items SET sent_text='', sent_at='' WHERE page=? AND id=?", (page, ident))
            self.finish(page, ident, 'failed', str(exc))
            raise
        note = ''
        if row['kind'] == 'comment':
            try:
                self.call(ident + '/comments', cfg['token'], body=dict(message='Dạ em nhắn tin riêng cho mình rồi, anh/chị kiểm tra tin nhắn giúp em nhé.'))
            except ValueError as exc:
                note = f'Đã nhắn riêng, chưa trả lời được dưới bài: {exc}'
        self.finish(page, ident, 'sent', note, result.get('message_id', ''), row['person'])

    def finish(self, page, ident, state, reason, reply_id='', person=None):
        with self.db() as db:
            db.execute('UPDATE items SET state=?, reason=?, reply_id=? WHERE page=? AND id=?', (state, reason, reply_id, page, ident))
            if person:
                db.execute('UPDATE people SET greeted=? WHERE page=? AND id=?', (now().isoformat(), page, person))

    # UI -----------------------------------------------------------------
    def product(self, body):
        price = body.get('price', 0)
        if type(price) is not int or not 0 <= price <= 10**9:
            raise ValueError('Giá tính bằng đồng, để trống nếu chưa có.')
        name = short(body.get('name', ''), 80, 'Tên hàng')
        if len(fold(name)) < 2:
            raise ValueError('Nhập tên hàng.')
        aliases = ', '.join(a.strip() for a in short(body.get('aliases', ''), 200, 'Tên gọi khác').split(',') if len(a.strip()) > 1)
        return (name, aliases, short(body.get('size', ''), 30, 'Size'), price, short(body.get('unit', '') or 'con', 16, 'Đơn vị'),
                int(body.get('stock') is True), short(body.get('note', ''), 120, 'Ghi chú'))

    def handle(self, body):
        action, choices = body.get('action'), None
        if action == 'connect':
            choices = self.connect(body)
        elif action == 'check':
            self.tick()
        elif action == 'send':
            self.send(body['page'], body['id'], body['text'])
        else:
            with self.db() as db:
                cfg = self.config(db)
                if action == 'mode':
                    if body['mode'] not in MODES:
                        raise ValueError('Chế độ không hợp lệ.')
                    if body['mode'] == 'auto' and not db.execute('SELECT 1 FROM products').fetchone():
                        raise ValueError('Thêm ít nhất một mặt hàng trước khi bật tự trả lời.')
                    fresh = body['mode'] == 'auto' and cfg['mode'] != 'auto'
                    self.put(db, mode=body['mode'], only_testers='0' if body.get('only_testers') is False else '1',
                             auto_since=now().isoformat() if fresh else cfg['auto_since'])
                    if body['mode'] != 'off':
                        self.wake.set()
                elif action == 'shop':
                    self.put(db, ship=short(body.get('ship', ''), 400, 'Thông tin ship'),
                             address=short(body.get('address', ''), 300, 'Địa chỉ'))
                elif action == 'product':
                    values = self.product(body)
                    if body.get('id'):
                        db.execute('UPDATE products SET name=?,aliases=?,size=?,price=?,unit=?,stock=?,note=? WHERE id=?', values+(body['id'],))
                    else:
                        db.execute('INSERT INTO products(name,aliases,size,price,unit,stock,note) VALUES (?,?,?,?,?,?,?)', values)
                elif action == 'remove_product':
                    db.execute('DELETE FROM products WHERE id=?', (body['id'],))
                elif action == 'person':
                    paused = int(body['paused'] is True)
                    # Clearing "greeted" makes the bot introduce itself again after a human.
                    db.execute("""UPDATE people SET tester=?, greeted=CASE WHEN paused=1 AND ?=0 THEN '' ELSE greeted END, paused=?
                               WHERE page=? AND id=?""", (int(body['tester'] is True), paused, paused, body['page'], body['person']))
                elif action == 'skip':
                    db.execute("UPDATE items SET state='skipped', reason='Anh bỏ qua' WHERE page=? AND id=? AND state IN ('draft','handoff','failed','unknown')",
                               (body['page'], body['id']))
                elif action == 'disconnect':
                    self.put(db, token='', mode='draft', only_testers='1', error='', checked='')
                elif action != 'list':
                    raise ValueError('Thao tác không hợp lệ.')
        return self.snapshot(choices)

    def snapshot(self, choices=None):
        with self.db() as db:
            cfg = self.config(db)
            items = [dict(r) for r in db.execute('''SELECT i.*, p.name, p.tester, p.paused FROM items i
                JOIN people p ON p.page=i.page AND p.id=i.person WHERE i.page=? AND i.state<>'replaced'
                ORDER BY i.state IN ('draft','handoff','failed','unknown') DESC, i.created DESC LIMIT 200''', (cfg['page'],))]
            products = [dict(r) for r in db.execute('SELECT * FROM products ORDER BY name,size')]
        return dict(connected=bool(cfg['token']), page=cfg['page'], name=cfg['name'], mode=cfg['mode'],
                    only_testers=cfg['only_testers'] == '1', ship=cfg['ship'], address=cfg['address'],
                    error=cfg['error'], checked=cfg['checked'], items=items, products=products, choices=choices)

    def loop(self):
        while True:
            try:
                self.tick()
            except Exception as exc:  # Keep the worker alive; show the cause in the tab.
                try:
                    with self.db() as db:
                        self.put(db, error=f'Lỗi đọc dữ liệu Page: {type(exc).__name__}')
                except sqlite3.Error:
                    pass
            self.wake.wait(POLL_SECONDS)
            self.wake.clear()
