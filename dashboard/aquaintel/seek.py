"""Things the shop wants to buy, looked up in everyone's sale posts of the last days."""
import re
import sqlite3
import time
from contextlib import closing, contextmanager

from .fishprices import prices
from .leads import CLOSED, ZONES, buying, posts, zone
from .listener import match, phrases
from .prices import fold

FIRST = ('dàn hồ 2 tầng, dàn hồ 3 tầng', 7)
NUMBERS = {'hai': 2, 'ba': 3, 'bon': 4, 'nam': 5}
COUNT = r'(\d|hai|ba|bon|nam)'
# "2 tần", "3 tằng", "2,3 tầng", "kệ 2 lần" all count tiers.
TIERS = re.compile(rf'(?<![\w.,/]){COUNT}(?:\s*(?:-|,|/|va|hoac|den)\s*{COUNT})?\s*(?:tang|tan|lau)\b(?! (?:loc|suat))')
SHELF = re.compile(rf'\bke {COUNT}()\s*lan\b')
RACK = re.compile(r'\b(?:dan|gian) (?:\d+ )?(?:ho|be|kieng|ke)\b|\b(?:chan )?ke (?:ho|be|sat|ca|kieng)\b|\bchan (?:sat|ho|be|ke)\b|\bke\b(?= \d)')
TANK = re.compile(r'\b(?:ho|be|chan|ke|dan|gian)\b')
# Trays, trickle filters and lamps have tiers too.
OTHER = re.compile(r'\b(?:khay|baki|mica|cong nghe|loc tang|gia the|ke lot|tu luoi|che mat|trang tri)\b')
MAKER = re.compile(r'\b(?:nhan (?:lam|dong|dat|gia cong)|lam (?:theo|moi)|theo (?:moi )?(?:yeu cau|mau)|dat (?:lam|hang)\b|can lam)')
CHAT = re.compile(r'\b(?:gop vui|cho (?:em|e|minh) hoi|xin (?:y kien|gia|dia chi)|tu van (?:giup|em|e)|bao nhieu (?:gian|dan|ke)|nhieu gian|chuyen ho|don ve sinh)\b')
SIZE = re.compile(r'(?<![\d.])\d(?:m\d*|\d{0,2})\s?(?:cm)?\s?[x*×-]\s?\d{2,3}\s?(?:cm)?\s?[x*×-]\s?\d{2,3}(?!\d)')


def counts(plain):
    """Tier numbers written in the text."""
    found = set()
    for rule in (TIERS, SHELF):
        for m in rule.finditer(plain):
            if not OTHER.search(plain[max(0, m.start()-25):m.end()]):
                found |= {int(NUMBERS.get(n, n)) for n in m.groups() if n}
    return found


def racks(words):
    """Tier numbers wanted, when the words ask for a tiered rack."""
    plain = fold(words)
    # "dàn hồ 2,3 tầng" reads as two alternatives.
    return counts(plain) | {int(n) for n in re.findall(r'(\d)(?=\s*,\s*\d\s*(?:tang|tan)\b)', plain)} if TANK.search(plain) else set()


def fits(text, words):
    """'exact', 'ask' or 'make', or None when the post does not sell the thing."""
    # Without accents "2 tặng hồ" would read as two tiers.
    plain = fold(re.sub(r'(?i)t(?:ặ|ặ)ng', 'cho', ' '.join((text or '').split())))
    if CLOSED.search(plain) or CHAT.search(plain) or buying(dict(text=text)):
        return None
    tiers = racks(words)
    if not tiers:
        return 'exact' if match(text, 'any', phrases(words)) else None
    written = counts(plain)
    if not RACK.search(plain) and not (written and TANK.search(plain)):
        return None
    if MAKER.search(plain):
        return 'make' if RACK.search(plain) or written & tiers else None
    if written:
        return 'exact' if written & tiers else None
    # A rack without a tier count. A single stand under one tank is not one.
    return 'ask' if re.search(r'\b(?:dan|gian) (?:\d+ )?(?:ho|be|kieng|ke)\b', plain) else None


def lookup(rows, words, days, place='', now=None):
    order, found = ('exact', 'ask', 'make'), []
    for row, text in posts(rows, days, now or time.time()):
        where = zone(text)
        if str(row['id']).startswith('radar/') or place and where and where != place or not (fit := fits(text, words)):
            continue
        plain = fold(text)
        found.append(dict(id=str(row['id']), fit=fit, text=text[:1500], url=row.get('url') or '', zone=where,
                          sizes=list(dict.fromkeys(m[0].strip() for m in SIZE.finditer(text)))[:4], prices=money(text, plain),
                          **{k: row.get(k) for k in ('published_at', 'published_precision', 'seen_at', 'seen_precision')}))
    return sorted(found, key=lambda f: order.index(f['fit']))


def money(text, plain):
    if len(text) != len(plain):
        return []
    spans = [p[:2] for p in prices(plain)] or [m.span() for m in re.finditer(r'(?<![\w.,])\d{1,2}\s?tr\s?\d{3}(?!\d)', plain)]    # "3tr700"
    return list(dict.fromkeys(text[a:b].strip() for a, b in spans))[:4]


@contextmanager
def connect(path, starter=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='wants'").fetchone():
            db.execute('CREATE TABLE wants (id INTEGER PRIMARY KEY, words TEXT, days INTEGER, zone TEXT)')
            db.execute('CREATE TABLE marks (post TEXT PRIMARY KEY, state TEXT)')
            if starter:
                db.execute('INSERT INTO wants(words,days,zone) VALUES (?,?,?)', (*FIRST, ''))
        yield db


def seek(path, body, rows):
    """rows() returns every saved post."""
    action = body.get('action', 'list')
    with connect(path) as db:
        if action == 'save':
            words, days, place = str(body.get('words') or '').strip(), body.get('days'), body.get('zone') or ''
            if not racks(words):
                phrases(words)
            if type(days) is not int or not 1 <= days <= 30:
                raise ValueError('Chọn từ 1 đến 30 ngày.')
            if place and place not in ZONES:
                raise ValueError('Khu vực không hợp lệ.')
            if body.get('id') is None:
                body['id'] = db.execute('INSERT INTO wants(words,days,zone) VALUES (?,?,?)', (words, days, place)).lastrowid
            else:
                db.execute('UPDATE wants SET words=?,days=?,zone=? WHERE id=?', (words, days, place, body['id']))
        elif action == 'delete':
            db.execute('DELETE FROM wants WHERE id=?', (body.get('id'),))
        elif action == 'mark':
            if body.get('state') not in ('', 'asked', 'skip') or not isinstance(body.get('post'), str):
                raise ValueError('Trạng thái không hợp lệ.')
            db.execute('INSERT INTO marks VALUES (?,?) ON CONFLICT(post) DO UPDATE SET state=excluded.state', (body['post'], body['state']))
        elif action != 'list':
            raise ValueError('Lệnh không hợp lệ.')
        wants = [dict(id=i, words=w, days=d, zone=z) for i, w, d, z in db.execute('SELECT id,words,days,zone FROM wants ORDER BY id')]
        states = dict(db.execute('SELECT post,state FROM marks'))
    current = next((w for w in wants if w['id'] == body.get('id')), wants[0] if wants else None)
    found = lookup(rows(), current['words'], current['days'], current['zone']) if current else []
    return dict(wants=wants, current=current and current['id'], posts=[dict(p, state=states.get(p['id'], '')) for p in found], zones=list(ZONES))
