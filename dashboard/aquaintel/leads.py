"""Deals: people looking for a fish, paired with the shop's stock and with other people's sale posts.

A pair is a hint to check by hand. Nothing here sends a message, and a fish in someone else's post is never
described as the shop's own.
"""
import re
import sqlite3
import time
from contextlib import closing, contextmanager
from datetime import datetime
from functools import lru_cache

from .classification import classify
from .classification.purpose import kind as purpose_of
from .classification.context import aligned
from .fishprices import fish_quotes, mentions, size_of
from .listener import CLOSED, purpose
from .prices import fold

BUYER_DAYS, SELLER_DAYS = 7, 14
# "Tìm cá thanh lý" wants a clearance, it does not hold one.
LOOKING = re.compile(r'^(?:[^.!?\n]{0,30}?\b)?(?:tim(?! (?:chu|nha|nguoi|ae|hieu|ban))|e thu|em thu|minh thu|can thu)\b(?!\s*(?:cod|mua xac))')
OFFERING = re.compile(r'\b(?:don ho|con sot|du (?:be|con|em|\d+)|de re|nhuong lai|can (?:share|ly|tl|thanh|th.nh)\b|giam \d+|da bay|len don|xa kho|'
                      r'de lai het|chat ho|ung ho e|bao cho anh em|tra lai minh|xac dien thoai|si va le|xem video|co video|show len|huu duyen|khay nhua)\b')
ZONES = {
    'Sài Gòn': r'sg|hcm|tphcm|tp hcm|sai gon|saigon|ho chi minh|q\.? ?\d{1,2}|quan \d{1,2}|go vap|thu duc|binh thanh|tan binh|tan phu|binh tan|hoc mon|'
               r'phu nhuan|binh chanh|nha be|cu chi|gigamall|binh duong|thuan an|di an|tdm|tan uyen|bien hoa|duc hoa|long an',
    'Hà Nội': r'hn|ha noi|hoai duc|cau dien|dan phuong|pham hung|dai la|chua boc|hai ba trung|cau giay|ha dong|long bien|mien bac|mb',
    'Đà Nẵng': r'da nang|dn',
}
ZONES = {name: re.compile(r'(?<!\w)(?:'+words+r')(?!\w)') for name, words in ZONES.items()}
# One taxonomy group can hold several fish that a buyer would not swap for one another.
FILA = {'fila', 'filla', 'hmbd', 'filamentosus', 'filamentosa', 'mi dem', 'my dem', 'mi bong dem', 'hong mi bong dem', 'bong dem'}
KINDS = {
    'Hồng mi bóng đêm': [FILA, {'mi an', 'hong mi an'}, {'mi gold', 'my gold', 'migold'}, {'mi lem'}],
    'Cá phượng hoàng': [{'dark ram', 'darkram', 'darrk ram'}, {'blue ram', 'bluram', 'blueram', 'german ram'}, {'bung lua', 'ph bung lua'},
                        {'ph lam'}, {'ph ballon', 'gold ballon'}],
    'Cichlid lùn': [{'bima', 'bimac'}, {'cacatuoides', 'caca'}, {'borelli'}, {'adoketa', 'ado gabriel'}, {'agassizi', 'agassizii'},
                    {'trifas', 'trifast', 'trifasciata'}, {'hongsloi'}, {'mac red', 'macmasteri'}, {'bita', 'bitaeniata'}],
    'Cichlid': [{'festivum', 'festivus'}, {'severum'}, {'cuu sung', 'cu sung'}],
    'Cá diếc': [{'diec anh dao'}, {'diec vay rong'}, {'diec chu t'}],
    'Cá chuột': [{'chuot panda'}, {'chuot cafe'}, {'chuot my', 'chuot meo'}, {'chuot ma thien'}],
    'Cá két': [{'ket panda'}, {'ket platium'}, {'ket hong dao'}],
    'Cá rồng': [{'huyet long'}, {'kim long'}, {'boi'}, {'rong vang'}, {'rong tim'}, {'rong xanh'}],
}
HUNTERS = {'Channa', 'Cá hổ', 'Cá rồng', 'Cá sấu hỏa tiễn', 'Cá trê', 'Cichlid', 'Tai tượng'}
TRAITS = {'longfin': r'\b(?:longfin|long fin|lf|ablf|vay dai)\b', 'albino': r'\b(?:al?bino|abi|ab|ablf)\b', 'cặp': r'\bcap\b', 'trống': r'\btrong\b', 'mái': r'\bmai\b'}
TRAITS = {name: re.compile(rule) for name, rule in TRAITS.items()}
SWAP = re.compile(r'\b(?:gl|giao luu|doi|doi sang|gl sang|qua)\s+(?:\w+\s+)?$')     # "có gl fila" wants fila in exchange.


@lru_cache(maxsize=16384)
def wanted(text):
    """The post is from someone who wants to buy."""
    plain = fold(aligned(' '.join((text or '').split()))[1])
    if CLOSED.search(plain) or OFFERING.search(plain):
        return False
    return purpose(text) == 'buy' or bool(LOOKING.search(plain)) or bool(re.search(r'\bco ai (?:thanh ly|tly|tl|pass|bay)\b', plain))


def buying(row):
    """The learned model decides. The rules only settle posts it is unsure about."""
    kind = purpose_of(row)
    return kind == 'want' or kind == 'unsure' and wanted(row.get('text') or '')


def zone(text):
    plain = fold(text or '')
    return next((name for name, rule in ZONES.items() if rule.search(plain)), None)


def span(text):
    """(from, to, unit) of a written size, or None. "8 trở lên" has no upper end."""
    plain = aligned(text)[1]
    written = size_of(plain)
    if written == '—':
        if re.search(r'\b(?:mam|uom|bot)\b', plain):
            return 1, 6, 'cm'
        return (11, 99, 'cm') if re.search(r'\bsize (?:coi|dai)\b', plain) else None
    numbers = [float(n.replace(',', '.')) for n in re.findall(r'\d+(?:,5(?!\d))?', written.replace(', ', ' '))]
    low, high, unit = min(numbers), max(numbers), 'ngón' if 'ngón' in written else 'cm'
    if '+' in written or re.search(r'\d\s*(?:cm\s*)?(?:tro len|do len)\b', plain):
        high = 99
    elif re.search(r'\d\s*(?:cm\s*)?(?:tro lai|do lai|tro xuong)\b', plain):
        low = 0
    return low, high, unit


def shown(size):
    if not size:
        return ''
    low, high, unit = size
    one = lambda n: f'{n:g}'.replace('.', ',')
    if (low, high) == (1, 6):
        return 'cá mầm'
    return ('từ '+one(low) if high == 99 else 'tới '+one(high) if low == 0 else one(low) if low == high else one(low)+'-'+one(high))+' '+unit


def kind_of(group, words):
    """Which fish inside its group, or None when the words only name the group."""
    plain = fold(aligned(words)[1])
    for index, names in enumerate(KINDS.get(group, ())):
        if any(re.search(rf'(?<![a-z]){re.escape(n)}(?![a-z])', plain) for n in names):
            return index
    return None


def goods(text, share=False):
    """Every fish a post names, each with the size and traits written next to it.

    share: one size speaks for all, as in "tìm fila sz 11 hoặc tambra". Sellers list sizes fish by fish.
    """
    found, lines = [], [aligned(line) for line in (text or '').splitlines() if line.strip()]
    whole = ' '.join(plain for _, plain in lines)
    for display, plain in lines:
        if CLOSED.search(plain):
            continue
        here = mentions(plain, display)
        if any(not m[2] for m in here):     # "đèn chơi phi tần" is about the lamp.
            continue
        here = [m for m in here if not SWAP.search(plain[:m[0]])]
        for i, (start, end, group, words) in enumerate(here):
            before = plain[here[i-1][1] if i else 0:start]
            after = plain[end:here[i+1][0] if i+1 < len(here) else len(plain)]
            found.append(dict(group=group, kind=kind_of(group, words), words=words.strip(), size=span(words+' '+after),
                              traits=[t for t, rule in TRAITS.items() if rule.search(before[-12:]+' '+words+' '+after)],
                              counted=bool(re.search(r'\d\s*(?:con|em|be|c|e|cap)?\s*$', before)) or span(words+' '+after) is not None))
        for m in re.finditer(r'\bca san moi\b', plain):
            found.append(dict(group='Cá săn mồi', kind=None, words='cá săn mồi', size=span(plain[m.end():]), traits=[], counted=True))
        for m in re.finditer(r'(?<!\w)(cw|l)\s?(\d{3})(?!\w)(?!\s*/)', plain):
            found.append(dict(group='Mã '+m[1].upper()+m[2], kind=None, words=m[1].upper()+m[2], size=span(plain[m.end():]), traits=[], counted=True))
    sizes = {g['size'] for g in found if g['size']}
    alone = not sizes       # A size on its own line belongs to the fish named above or below it.
    sizes = sizes or {s for s in [span(whole)] if s}
    for g in found:
        if not g['size'] and len(sizes) == 1 and (share or alone):
            g['size'] = next(iter(sizes))
    unique = {}
    for g in found:
        unique.setdefault((g['group'], g['kind'], g['size']), g)
    return list(unique.values())


def pair(want, have):
    """None when they cannot be the same goods, else what still has to be asked."""
    if want['group'] != have['group'] and not (want['group'] == 'Cá săn mồi' and have['group'] in HUNTERS):
        return None
    ask = ['đúng loại'] if want['group'] == 'Albino' else []
    if want['group'] == have['group']:
        if want['kind'] is not None and have['kind'] is not None and want['kind'] != have['kind']:
            return None
        if want['kind'] != have['kind']:
            ask.append('đúng loại')
    if want['size'] and have['size'] and want['size'][2] == have['size'][2]:
        if want['size'][0] > have['size'][1] or have['size'][0] > want['size'][1]:
            return None
    elif want['size'] or not have['size']:
        ask.append('size')
    missing = [t for t in want['traits'] if t not in have['traits']]
    if {'trống', 'mái'} & set(missing) and {'trống', 'mái'} & set(have['traits']):
        return None
    return ask+missing


def when(row):
    try:
        return datetime.fromisoformat(row.get('published_at') or row.get('seen_at') or row.get('collected_at') or '').timestamp()
    except (TypeError, ValueError):
        return 0


def posts(rows, days, now):
    """Recent posts, newest first, without reposts."""
    seen = set()
    for row in sorted(rows, key=when, reverse=True):
        text = row.get('text') or ''
        key = ' '.join(fold(text).split())
        if key and now-days*86400 <= when(row) and key not in seen:
            seen.add(key)
            yield row, text


def selling(row):
    kind = purpose_of(row)
    return kind == 'offer' or kind == 'unsure' and offered(row.get('text') or '')


def offered(text):
    plain = fold(text)
    if wanted(text) or '?' in text or re.search(r'\b(?:da bay|da ban|bao nhieu|bao nhiu|hoi|tu van|xin|cach|sao|nhi)\b', plain):
        return False
    return purpose(text) == 'sell' or len(plain) < 160 and size_of(aligned(text)[1]) != '—'


def in_stock(products):
    """Living fish in the shop, in the same shape as a sale post."""
    for item in products:
        if item['unit'] == 'con' and item['left'] > 0:
            for g in goods('cá '+item['name']) or [dict(group=None, kind=None, words=item['name'], size=None, traits=[])]:
                cost = next((lot['each'] for lot in item['lots'] if lot['left'] > 0), None)
                yield dict(g, name=item['name'], left=item['left']/1000, cost=cost)


def label(g):
    return (g['words']+(' '+shown(g['size']) if g['size'] else '')).strip()


def deals(rows, products=(), now=None):
    """Buyers, newest first. Those with something to offer carry it in 'matches'."""
    now = now or time.time()
    offers = []
    for row, text in posts(rows, SELLER_DAYS, now):
        if not str(row['id']).startswith('radar/') and selling(row):
            kinds = classify(row)['categories']
            if 'fish' not in kinds:
                continue
            quotes = fish_quotes(row, False)
            for g in goods(text):
                if len(kinds) > 1 and not g['counted']:     # A gear list may name fish it is made for.
                    continue
                price = next((q for q in quotes if fold(g['words']) in fold(q['Dòng']) or fold(q['Dòng']) in fold(g['words'])), None)
                offers.append(dict(g, row=row, text=text, zone=zone(text), price=price))
    shop = list(in_stock(products))
    result = []
    for row, text in posts(rows, BUYER_DAYS, now):
        if not buying(row):
            continue
        want, place, matches = goods(text, True), zone(text), []
        for have in shop:
            plain = fold(text)
            asks = [a for a in (pair(w, have) for w in want) if a is not None]
            if asks or have['group'] is None and re.search(rf'(?<!\w){re.escape(fold(have["name"]).removeprefix("ca "))}(?!\w)', plain):
                ask = min(asks, key=len) if asks else ['đúng loại']
                matches.append(dict(own=True, name=have['name'], ask=ask, left=have['left'], cost=have['cost'], near=True))
        taken = set()
        for have in offers:
            if have['row']['id'] in taken or have['row']['id'] == row['id'] or place and have['zone'] and place != have['zone']:
                continue
            asks = [a for a in (pair(w, have) for w in want) if a is not None]
            if asks and len(min(asks, key=len)) <= 2:
                taken.add(have['row']['id'])
                ask = min(asks, key=len)
                price = have['price']
                matches.append(dict(own=False, name=label(have), ask=ask+([] if have['zone'] and place else ['khu vực']), near=bool(place and place == have['zone']),
                                    zone=have['zone'], price=price and price['Giá gốc'], each=price and price['Đơn giá'], unit=price and price['Đơn vị'],
                                    url=have['row'].get('url') or '', text=have['text'][:600], published_at=have['row'].get('published_at')))
        matches.sort(key=lambda m: (not m['own'], len(m['ask'])))
        if not want or not {'fish', 'unknown'} & set(classify(row)['categories']):
            continue
        result.append(dict(id=str(row['id']), text=text[:1500], url=row.get('url') or '', want=', '.join(dict.fromkeys(label(w) for w in want)),
                           zone=place, matches=matches[:5], more=max(0, len(matches)-5),
                           sure=any(m['own'] and 'đúng loại' not in m['ask'] or m['near'] and set(m['ask']) <= {'size', 'cặp'} and len(m['ask']) < 2 for m in matches), message=message(want, matches),
                           **{k: row.get(k) for k in ('published_at', 'published_precision', 'seen_at', 'seen_precision')}))
    return result


def message(want, matches):
    """A first message to copy. It never claims fish that the shop does not hold."""
    if not matches:
        return ''
    first = matches[0]
    hello = f"Chào bác, em thấy bác đang tìm {label(want[0]) if len(want) == 1 else ' hoặc '.join(label(w) for w in want[:3])}. "
    if first['own']:
        check = f"Để em xem lại {' và '.join(first['ask'])} rồi gửi hình với giá" if first['ask'] else 'Em gửi hình với giá'
        return hello+f"Bên em đang có {first['name']}. {check}, bác cần mấy con ạ?"
    return hello+'Em thấy có chỗ đang bán, để em hỏi còn hàng không rồi báo giá. Bác cần mấy con ạ?'


@contextmanager
def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS deals (id TEXT PRIMARY KEY, state TEXT, created REAL)")
        yield db


STATES = ('new', 'seen', 'sent', 'skip')


def remember(path, found):
    """Light the bell once per buyer. Deals already there on the first run are listed quietly."""
    with connect(path) as db:
        # Sync can create this file before the first run here.
        first = not db.execute('PRAGMA user_version').fetchone()[0] and not db.execute('SELECT 1 FROM deals').fetchone()
        db.execute('PRAGMA user_version=1')
        db.executemany('INSERT OR IGNORE INTO deals VALUES (?,?,?)',
                       [(d['id'], 'seen' if first else 'new', time.time()) for d in found if d['sure']])


def unread(path):
    if not path.is_file():
        return 0
    with connect(path) as db:
        return db.execute("SELECT count(*) FROM deals WHERE state='new'").fetchone()[0]


def handle(path, body, find):
    """find() returns the current deals."""
    action = body.get('action', 'list')
    if action == 'mark':
        if body.get('state') not in STATES[1:] or not isinstance(body.get('id'), str):
            raise ValueError('Trạng thái không hợp lệ.')
        with connect(path) as db:
            db.execute('INSERT INTO deals VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET state=excluded.state', (body['id'], body['state'], time.time()))
    elif action == 'seen':
        ids = body.get('ids')
        if not isinstance(ids, list) or len(ids) > 2000 or not all(isinstance(i, str) for i in ids):
            raise ValueError('Danh sách không hợp lệ.')
        with connect(path) as db:
            db.executemany("UPDATE deals SET state='seen' WHERE id=? AND state='new'", [(i,) for i in ids])
        return dict(unread=unread(path))
    elif action != 'list':
        raise ValueError('Lệnh không hợp lệ.')
    found = find()
    remember(path, found)
    with connect(path) as db:
        states = dict(db.execute('SELECT id,state FROM deals'))
    return dict(deals=[dict(d, state=states.get(d['id'], 'seen')) for d in found], unread=unread(path))


class DealWatcher:
    """Look for new pairs whenever saved posts change."""
    def __init__(self, path, stamp, find):
        self.path, self.stamp, self.find, self.last = path, stamp, find, None

    def check(self):
        stamp = self.stamp()
        if stamp != self.last:
            remember(self.path, self.find())
            self.last = stamp

    def loop(self):
        while True:
            try:
                self.check()
            except (ValueError, KeyError, OSError, sqlite3.Error):
                pass
            time.sleep(30)
