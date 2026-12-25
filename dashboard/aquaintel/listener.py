"""Watch rules over collected posts. Alerts stay inside the app, never in macOS."""
import hashlib
import json
import re
import sqlite3
import time
import unicodedata
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from functools import lru_cache

from .classification import TAXONOMY
from .classification.purpose import read
from .prices import PRICE, fold, sign
from .spelling import typo

# What the poster is doing, not what the owner of this app is doing.
KINDS = {'any': 'Mọi tin', 'buy': 'Có người tìm mua', 'sell': 'Có người rao bán'}
# Fish whose aliases are true synonyms. Other groups mix brands and sub-types.
SAME = ('Hồng mi bóng đêm', 'Congo', 'Cá dĩa', 'Cá thần tiên', 'Cá bảy màu', 'Sóc đầu đỏ', 'Cá tứ vân',
        'Krishna', 'Asiatica', 'Rubro', 'Tambra', 'Auranti', 'Diamond', 'Ranchu', 'Oranda', 'Lan thọ')
WORDS = {'giàn': 'dàn', 'gian': 'dan', 'kệ': 'dàn', 'ke': 'dan', 'bể': 'hồ', 'be': 'ho', 'kiếng': 'kính', 'kieng': 'kinh',
         'hai': '2', 'ba': '3', 'bốn': '4', 'bon': '4',
         'tần': 'tầng'}
# Bump when matching improves, so posts it newly finds in old data do not light the bell.
MATCHING = 3

CLOSED = re.compile(r'\b(?:da (?:chot|ban|bay|mua|co chu|tim duoc|du)|het hang|khong (?:can )?mua|ngung ban)\b')
# Sellers also write "ai cần mua ib" and "tìm chủ mới".
OFFER = re.compile(r'\b(?:(?:ai|nao|ae|ace|anh em) (?:can|muon|mua|lay|bat|thich|quan tam)|nhu cau|tim (?:chu|nha|nguoi))\b')
BUY = re.compile(r'\b(?:(?:can|tim|muon|xin|thu|hoi|dang can) mua|(?:can|dang|muon) (?:tim|kiem)|can thu|'
                 r'(?:ai|nao) (?:con |dang )?(?:ban|du|de lai)|can \d+|'
                 r'(?:ai|nao)(?: \w+){0,4}? (?:pass|nhuong|thanh ly|chia(?! se)|co(?! (?:hung|dieu kien|duyen|ib|kinh nghiem)))|'
                 r'(?:cho|shop) nao ban|mua o dau|o dau ban|chia lai cho)\b')
SELL = re.compile(r'\b(?:can (?:ban|ra|tru|nhuong|pass|bay|sang)|tha(?:nh|hn|n|h) l[iy]|thy l\w+|tly|tli|tl (?=(?:bo|ho|be|dan|gian|ca|loc|den|may)\b)|pass|xa (?:hang|dan|ho|kho)|nhuong lai|sang lai|'
                  r'ban (?:nhanh|re|gap|lai|luon|si|le|ca|ho|dan)|co san|san hang|hang moi|moi ve|gia ban|don ho|bao ship)\b')
# One-word signals collide once accents are dropped (tìm/tím/tim, bán/bạn).
WANT = r'\btìm\b|(?<!cá )\bkiếm\b|\bcần\b(?! (?:bán|ra|trừ|nhượng|pass|bay|sang|tặng|thanh|xả|dọn|giao|gl|thơ|lưu|biết|hỏi|tư|để|phải|giúp|cù|giảm))'
HAVE = r'\bbán\b'


def accented(text):
    return unicodedata.normalize('NFC', text or '').lower()


def strict(pattern, line):
    """Trust accents when the writer used them, else compare the bare letters."""
    if line.isascii():
        return re.search(fold(pattern), line)
    return re.search(pattern, line)


def intent(line):
    line = accented(line)
    plain = fold(line)
    if slang := sign(line):
        return slang
    if OFFER.search(plain):
        return 'sell'
    if BUY.search(plain):
        return 'buy'
    if SELL.search(plain):
        return 'sell'
    if strict(WANT, line):
        return 'buy'
    if strict(HAVE, line) or PRICE.search(line):
        return 'sell'
    return None


def tokens(text):
    # Without accents "tan" is only a typo for "tang" right after a number.
    text = re.sub(r'(\d\s*)tan\b', r'\1tang', accented(text))
    return [WORDS.get(t, t) for t in re.findall(r'\d+|[^\W\d_]+', text)]


@lru_cache(maxsize=65536)
def same(want, word):
    """2 tầng matches "2 tang" but not "2 tặng"."""
    if fold(want) != fold(word):
        return False
    marks = [sorted(c for c in unicodedata.normalize('NFD', w.replace('đ', 'd\u0335')) if ord(c) > 127) for w in (want, word)]
    return not marks[0] or not marks[1] or marks[0] == marks[1]


def phrases(text):
    """Commas separate alternatives. Known fish names bring their aliases."""
    if not isinstance(text, str) or len(text) > 300:
        raise ValueError('Từ khóa tối đa 300 ký tự.')
    typed = [t.strip() for t in re.split(r'[,;\n]', text) if t.strip()]
    if not typed or len(typed) > 12:
        raise ValueError('Nhập từ 1 đến 12 từ khóa, cách nhau bằng dấu phẩy.')
    result, last = {}, []
    for item in typed:
        words = tokens(item)
        if len(words) == 2 and words[0].isdigit() and len(last) > 2 and last[-2].isdigit() and last[-1] == words[1]:
            # "dàn hồ 2 tầng, 3 tầng" means two racks, not any three-tier thing.
            words = last[:-2]+words
            item = ' '.join(words)
        last = words
        if len(words) > 10 or not any(len(w) > 1 and not w.isdigit() for w in words):
            raise ValueError(f'Từ khóa “{item}” quá ngắn hoặc quá dài.')
        result.setdefault(tuple(words), item)
        groups = [[name, *TAXONOMY['fish']['entities'][name]] for name in SAME]
        known = [g for g in groups if fold(accented(item)).removeprefix('ca ') in {fold(a).removeprefix('ca ') for a in g}]
        # The keyword itself may be misspelled: "hồng my" is still hồng mi.
        known = known or [g for g in groups if any(misspelling(words, tokens(a)) for a in g)]
        for group in known if len(known) == 1 else []:
            for alias in group:
                result.setdefault(tuple(tokens(alias)), alias)
    return result


def misspelling(words, name):
    wrong = [(a, b) for a, b in zip(name, words) if not same(a, b)]
    return len(words) == len(name) and len(wrong) == 1 and typo(*wrong[0], len(name) == 1)


def find(words, stream):
    """Index of the first hit. Long phrases may be reordered: "dàn 6 hồ 3 tầng"."""
    size = len(words)
    if size < 3:
        return next((i for i in range(len(stream)-size+1)
                     if all(same(w, stream[i+j]) for j, w in enumerate(words))), None)
    for start, first in enumerate(stream):
        if not any(same(w, first) for w in words):
            continue
        window = stream[start:start+size+4]
        if all(any(same(w, t) for t in window) for w in words) and all(
                counted(w, words[i+1], window) for i, w in enumerate(words[:-1])
                if w.isdigit() and not words[i+1].isdigit()):
            return start
    return None


def counted(number, unit, window):
    """The number must belong to its unit, allowing "2-3 tầng"."""
    for i, word in enumerate(window):
        if word == number:
            rest = next((t for t in window[i+1:] if not t.isdigit()), None)
            if rest and same(unit, rest):
                return True
    return False


def prepare(text):
    lines = [line.strip() for line in (text or '').splitlines() if line.strip()]
    stream, owner = [], []
    for number, line in enumerate(lines):
        words = tokens(line)
        stream += words
        owner += [number]*len(words)
    return lines, stream, owner, {fold(w) for w in stream}


def misspelled(wanted, stream, vocabulary):
    """The wanted phrases as this text spells them, with at most one word wrong."""
    present = set(stream)
    for words in wanted:
        missing = [i for i, w in enumerate(words) if fold(w) not in vocabulary]
        if len(missing) > 1:
            # "hongmi" for "hồng mi"
            joined = fold(''.join(words))
            if len(joined) > 4 and joined in vocabulary:
                yield (joined,)
            continue
        for i in missing or range(len(words)):
            for word in present:
                if word != words[i] and typo(words[i], word, len(words) == 1):
                    yield (*words[:i], word, *words[i+1:])


def match(text, kind, wanted, ready=None):
    """Return the line that matched, or None. Correct spelling is tried first."""
    ready = ready or prepare(text)
    return hit_line(kind, wanted, ready) or hit_line(kind, misspelled(wanted, ready[1], ready[3]), ready)


def hit_line(kind, wanted, ready):
    lines, stream, owner, vocabulary = ready
    meaning = None
    for words in wanted:
        if not all(fold(w) in vocabulary for w in words):
            continue
        meaning = meaning or [intent(line) for line in lines]
        offset = 0
        while (hit := find(words, stream[offset:])) is not None:
            number = owner[offset+hit]
            offset += hit+1
            if CLOSED.search(fold(lines[number])):
                continue
            # A bare list line takes the meaning of its heading, then of the text below.
            around = [meaning[number], *reversed(meaning[:number]), *meaning[number+1:]]
            if kind == 'any' or next((m for m in around if m), None) == kind:
                return lines[number]
    return None


def purpose(text):
    """The first line that says buying or selling decides for the whole post."""
    for line in (text or '').splitlines():
        if line.strip() and not CLOSED.search(fold(line)) and (meaning := intent(line)):
            return meaning
    return None


SIDES = {'offer': 'sell', 'want': 'buy', 'question': 'question', 'talk': 'talk'}


def stance(row, text, comment=None):
    """What a whole post is for, as learned from labelled posts. Comments and doubtful posts go by the rules."""
    known = SIDES.get(read(text, row.get('source') or '')[0]) if comment is None else None
    return known or purpose(text)


def feed(rows, kind='any', words='', limit=200):
    """Newest posts first. No words means every post. Undated posts come last."""
    if kind not in KINDS:
        raise ValueError('Chọn loại tin cần xem.')
    wanted = phrases(words) if words.strip() else None
    found = {}
    for row in rows:
        for comment, text in texts(row):
            if comment is not None and not wanted and kind != 'buy':
                break  # Loose comments would bury the posts.
            if wanted:
                line = match(text, kind, wanted)
                if not line or kind != 'any' and stance(row, text, comment) in ('question', 'talk'):
                    continue
            elif kind != 'any' and stance(row, text, comment) != kind:
                continue
            else:
                line = next((s.strip() for s in text.splitlines() if s.strip()), '')
            plain = ' '.join(fold(text).split())
            digest = hashlib.sha256(plain.encode()).hexdigest()
            source = str(row['id']) if comment is None else f"{row['id']}/{digest if comment == 'text' else comment}"
            when = dates(row, None if comment is None else source.rsplit('/', 1)[1])
            item = dict(id=source, post=starred(row['id']), line=line[:300], text=text[:1500], url=row.get('url') or '', comment=comment is not None, purpose=stance(row, text, comment), **when)
            key = plain if len(plain) >= 40 else source
            if key not in found or newest(item) > newest(found[key]):
                found[key] = item
    items = sorted(found.values(), key=newest, reverse=True)
    return dict(posts=items[:limit], total=len(items))


def search(rows, words):
    """Posts holding any of the comma-separated words, in the post or its comments, misspelled or not."""
    try:
        wanted = phrases(words)
    except ValueError:
        return []  # Too short to look for. The page still finds the literal text.
    return [str(row['id']) for row in rows if any(match(text, 'any', wanted) for _, text in texts(row))]


def newest(item):
    return bool(item['published_at']), moment(dict(item, created=0))


@contextmanager
def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='rules'").fetchone():
            db.execute(f'PRAGMA user_version={MATCHING}')
        db.execute('CREATE TABLE IF NOT EXISTS rules (id INTEGER PRIMARY KEY, kind TEXT, words TEXT, enabled INTEGER)')
        db.execute('''CREATE TABLE IF NOT EXISTS alerts (id INTEGER PRIMARY KEY, rule INTEGER, source TEXT, content TEXT,
                      payload TEXT, seen INTEGER, created REAL, UNIQUE(rule,source), UNIQUE(rule,content))''')
        tables(db)
        yield db


def tables(db, schema=''):
    # Each Mac finds alerts by itself. Only what was read (1) or erased (2) is shared, by wording.
    db.execute(f'CREATE TABLE IF NOT EXISTS {schema}heard (kind TEXT, words TEXT, content TEXT, state INTEGER, PRIMARY KEY(kind,words,content))')
    # Rules from another Mac, waiting for their old posts to be listed.
    db.execute(f'CREATE TABLE IF NOT EXISTS {schema}fresh (rule INTEGER PRIMARY KEY)')


def settle(db, schema=''):
    """Give an alert the furthest state it reached on any Mac."""
    db.execute(f'''INSERT INTO {schema}heard SELECT r.kind,r.words,a.content,CASE WHEN a.payload IS NULL THEN 2 ELSE a.seen END
                   FROM {schema}alerts a JOIN {schema}rules r ON r.id=a.rule WHERE a.rule NOT IN (SELECT rule FROM {schema}fresh)
                   ON CONFLICT(kind,words,content) DO UPDATE SET state=excluded.state WHERE excluded.state>state''')
    for state, change in ((1, 'seen=1'), (2, 'seen=1,payload=NULL')):
        db.execute(f'''UPDATE {schema}alerts SET {change} WHERE (seen=0 OR {state}=2 AND payload IS NOT NULL) AND EXISTS
                       (SELECT 1 FROM {schema}rules r JOIN {schema}heard h ON h.kind=r.kind AND h.words=r.words
                        WHERE r.id=alerts.rule AND h.content=alerts.content AND h.state>={state})''')


def backfill(db, rows):
    """List old posts for rules that came from another Mac. Those still unread there stay unread here."""
    for rule in db.execute('SELECT id,kind,words FROM rules WHERE enabled=1 AND id IN (SELECT rule FROM fresh)').fetchall():
        record(db, [rule], rows, 1)
        db.execute('UPDATE alerts SET seen=0 WHERE rule=? AND content IN (SELECT content FROM heard WHERE kind=? AND words=? AND state=0)', rule)
        db.execute('DELETE FROM fresh WHERE rule=?', rule[:1])


def texts(row):
    yield None, row.get('text') or ''
    for comment in row.get('comments') or []:
        if isinstance(comment, dict):
            yield comment.get('id') or 'text', comment.get('text') or ''


DATES = ('published_at', 'published_precision', 'seen_at', 'seen_precision')


def dates(row, comment=None):
    """A comment has its own date. When the app first saw it is known for the post only."""
    result = {k: row.get(k) for k in DATES}
    result['seen_at'] = result['seen_at'] or row.get('collected_at')
    if comment is not None:
        found = next((c for c in row.get('comments') or [] if isinstance(c, dict) and comment in (
            c.get('id'), hashlib.sha256(' '.join(fold(c.get('text') or '').split()).encode()).hexdigest())), {})
        result.update({k: found.get(k) for k in DATES[:2]})
    return result


def starred(pid):
    """The ID to star. Radar leads are not in Dữ liệu, so they have none."""
    return None if str(pid).startswith('radar/') else str(pid)


def current_dates(alert, source, rows):
    """Later scans can learn a date the alert did not have. Also names the saved post it came from."""
    post, comment = (source, None) if source in rows else source.rsplit('/', 1) if '/' in source else (source, None)
    live = dict(dates(rows[post], comment), post=starred(post)) if post in rows else {}
    if not live.get('published_at'):
        live.update({k: alert.get(k) for k in DATES[:2]})
    if not live.get('seen_at'):
        live.update({k: alert.get(k) for k in DATES[2:]})
    live['seen_at'] = live['seen_at'] or datetime.fromtimestamp(alert['created'], timezone.utc).isoformat()
    return dict(alert, **live)


def moment(alert):
    try:
        return datetime.fromisoformat(alert['published_at'] or alert['seen_at']).timestamp()
    except (ValueError, TypeError):
        return alert['created']


def record(db, rules, rows, seen=0):
    """Reposts and repeated scans of one post raise a single alert per rule."""
    before = db.total_changes
    rules = [(rule, kind, phrases(words)) for rule, kind, words in rules]
    for row in rows if rules else []:
        for comment, text in texts(row):
            ready = prepare(text)
            for rule, kind, wanted in rules:
                line = match(text, kind, wanted, ready)
                if not line or kind != 'any' and stance(row, text, comment) in ('question', 'talk'):
                    continue
                plain = ' '.join(fold(text).split())
                content = hashlib.sha256(plain.encode()).hexdigest()
                source = str(row['id']) if comment is None else f"{row['id']}/{content if comment == 'text' else comment}"
                if len(plain) < 40:
                    # Short wording such as "Tìm fila" can come from different people.
                    content = source
                payload = dict(line=line[:300], text=text[:1500], url=row.get('url') or '', comment=comment is not None, old=bool(seen),
                               **dates(row, None if comment is None else source.rsplit('/', 1)[1]))
                db.execute('INSERT OR IGNORE INTO alerts(rule,source,content,payload,seen,created) VALUES (?,?,?,?,?,?)',
                           (rule, source, content, json.dumps(payload, ensure_ascii=False), seen, time.time()))
    return db.total_changes-before


def active(db):
    return db.execute('SELECT id,kind,words FROM rules WHERE enabled=1').fetchall()


def offer(path, rows, seen=0):
    """Check new rows. Does nothing until the first rule exists."""
    if not rows or not path.is_file():
        return 0
    with connect(path) as db:
        return record(db, active(db), rows, seen)


def recheck(path):
    """Drop alerts that the current matching no longer accepts, such as a sale once read as a request."""
    with connect(path) as db:
        rules = {i: (kind, phrases(words)) for i, kind, words in db.execute('SELECT id,kind,words FROM rules')}
        for ident, rule, payload in db.execute('SELECT id,rule,payload FROM alerts WHERE payload IS NOT NULL').fetchall():
            text = json.loads(payload)['text']
            # Longer texts were cut when saved, so the match may lie in the missing part.
            if rule in rules and len(text) < 1500 and not match(text, *rules[rule]):
                db.execute('DELETE FROM alerts WHERE id=?', (ident,))


class Watcher:
    """Pick up rows that did not come from the live scan: synced Macs and the radar."""
    def __init__(self, path, stamp, saved):
        self.path, self.stamp, self.saved = path, stamp, saved
        self.last = None
        self.checked = set()

    def check(self):
        if not self.path.is_file():
            return
        stamp = self.stamp()
        with connect(self.path) as db:
            waiting = db.execute('SELECT 1 FROM fresh JOIN rules ON id=rule WHERE enabled=1').fetchone()
        if stamp == self.last and not waiting:
            return
        fresh = {}
        for row in self.saved():
            fresh[row['id'], tuple(texts(row))] = row
        with connect(self.path) as db:
            old = db.execute('PRAGMA user_version').fetchone()[0] < MATCHING
            backfill(db, fresh.values())
        offer(self.path, [row for key, row in fresh.items() if key not in self.checked], int(old))
        if old:
            recheck(self.path)
            with connect(self.path) as db:
                db.execute(f'PRAGMA user_version={MATCHING}')
        with connect(self.path) as db:
            settle(db)
        self.checked = set(fresh)
        self.last = stamp

    def loop(self):
        while True:
            try:
                self.check()
            except (ValueError, KeyError, OSError, sqlite3.Error):
                pass
            time.sleep(15)


def unread(path):
    if not path.is_file():
        return 0
    with connect(path) as db:
        return db.execute('SELECT count(*) FROM alerts WHERE seen=0').fetchone()[0]


def listener(path, body, saved):
    """saved() returns stored rows, for matching new rules and for dating the alerts."""
    action = body.get('action', 'list')
    if action == 'feed':
        return feed(saved(), body.get('kind', 'any'), str(body.get('words') or ''), min(max(int(body.get('limit', 200)), 1), 2000))
    if action == 'search':
        return dict(ids=search(saved(), str(body.get('words') or '')))
    added = None
    rows = []
    if action == 'save':
        kind, words = body['kind'], body['words']
        if kind not in KINDS:
            raise ValueError('Chọn loại tin cần nghe.')
        phrases(words)
        rows = saved()
    elif action == 'toggle' and body['enabled'] is True:
        rows = saved()
    with connect(path) as db:
        if action == 'save':
            ident = body.get('id')
            if ident is None:
                if db.execute('SELECT count(*) FROM rules').fetchone()[0] >= 30:
                    raise ValueError('Tối đa 30 mục đang nghe.')
                if db.execute('SELECT 1 FROM rules WHERE kind=? AND words=?', (kind, words.strip())).fetchone():
                    raise ValueError('Mục này đã có trong danh sách.')
                ident = db.execute('INSERT INTO rules(kind,words,enabled) VALUES (?,?,1)', (kind, words.strip())).lastrowid
            else:
                if not db.execute('UPDATE rules SET kind=?,words=? WHERE id=?', (kind, words.strip(), ident)).rowcount:
                    raise ValueError('Mục này không còn.')
                db.execute('DELETE FROM alerts WHERE rule=?', (ident,))
            # Old posts are listed for reference, without lighting the bell.
            added = record(db, [(ident, kind, words)], rows, 1)
        elif action == 'toggle':
            db.execute('UPDATE rules SET enabled=? WHERE id=?', (int(body['enabled'] is True), body['id']))
            # Posts missed while paused are listed as old ones.
            record(db, [r for r in active(db) if r[0] == body['id']], rows, 1)
        elif action == 'delete':
            db.execute('DELETE FROM alerts WHERE rule=?', (body['id'],))
            db.execute('DELETE FROM rules WHERE id=?', (body['id'],))
        elif action == 'read':
            db.execute('UPDATE alerts SET seen=1 WHERE id=?', (body['id'],))
        elif action == 'read_all':
            # Only what was on screen. A newer alert must keep its dot.
            db.execute('UPDATE alerts SET seen=1 WHERE id<=?', (body['upto'],))
        elif action != 'list':
            raise ValueError('Lệnh không hợp lệ.')
        rules = [dict(id=i, kind=k, words=w, enabled=bool(e), also=list({fold(v): v for v in reversed(phrases(w).values()) if fold(v) not in fold(w)}.values())[::-1])
                 for i, k, w, e in db.execute('SELECT * FROM rules ORDER BY id DESC')]
        found = db.execute('SELECT id,rule,payload,seen,created,source FROM alerts WHERE payload IS NOT NULL').fetchall()
        posts = {str(r['id']): r for r in (rows or saved())} if found and saved else {}
        alerts = [current_dates(dict(json.loads(p), id=i, rule=r, seen=bool(s), created=c), source, posts)
                  for i, r, p, s, c, source in found]
        alerts = sorted(alerts, key=lambda a: (a['seen'], -moment(a)))[:200]
        count = db.execute('SELECT count(*) FROM alerts WHERE seen=0').fetchone()[0]
    return dict(rules=rules, alerts=alerts, unread=count, added=added)
