"""Clean a post and read its facts before it is saved.

Every way into the app (the Mac collector, the command line, feed imports) goes through refine(), so the rest of
the app sees one clean text and the same prices, sizes, places and contacts. The words from Facebook stay in
raw_text whenever cleaning changed them. Anything uncertain is left out or named in 'issues', never guessed.
"""
import hashlib
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from .classification import purpose
from .classification.context import aligned
from .fishprices import ASK, COST, MONEY, amount
from .leads import zone

HIDDEN = re.compile(r'[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\u00ad]')
STYLED = re.compile('[\U0001d400-\U0001d7ff\uff01-\uff5e]+')
# Text from the button under a long post, not from its author.
BUTTON = re.compile(r'\s*(?:Ẩn bớt|See less)\s*$', re.I)
CUT = re.compile(r'(?:…|\.\.\.)?\s*(?:Xem thêm|See more)\s*$', re.I)

DIGITS = dict(o='0', khong='0', mot='1', hai='2', ba='3', bon='4', tu='4', nam='5', lam='5', sau='6', bay='7', tam='8', chin='9')
DIGIT = r'(?:\d|khong|mot|hai|ba|bon|tu|nam|lam|sau|bay|tam|chin|o)'
PHONE = re.compile(rf'(?<![\w])(?:\+?84|0|o)(?:[\s.,_\-]{{0,3}}{DIGIT}){{9}}(?!\s?\d)')

UNIT = r'(?:con|be|em|cap|cai|chiec|bo|tui|bich|goi|hop|lon|chai|hu|ki|kg|ky|lit|thanh|cuc|vien|cay|chau|bui|gio|met|cuon|tam|mieng|bong|combo|ket|kell?|c)'
PER = rf'(?:\d{{0,3}}\s*{UNIT}|1)'
O = r'[\do]'
NUMBER = rf'[1-9]{O}{{1,3}}'
STOP = r'(?![\w%]|\s*(?:cm|mm|m|w|l|li|ly|lit|kg|g|gam|gr|ngon|thang|ngay|nam|tuoi|tang|size|x|×|\*|\+|con|be|cai|bo|cap)(?!\w)|[.,/x×*-]\s*\d)'
# A bare number is a price where the words before it leave no other reading: "=350", "tổng 300", "giá 1500".
SAID = re.compile(rf'(?:=|\b(?:gia|tong|chi tu|dong gia)\s*[:=]?)\s*(?P<n>{NUMBER}){STOP}'
                  rf'|(?<!dia )\b(?:all|chi|tat ca|het|combo|thanh ly|tl|lay)\s*[:=]?\s*(?P<n2>[1-9]{O}{{2,3}}){STOP}|^\W*(?P<n3>[1-9]\d?0)(?= (?:tat|all|het|ca)\b)')
EACH = re.compile(rf'(?<![\w.,/-])(?P<n>{NUMBER})\s*(?:/|1(?= (?:con|cai|bo|cap)))\s*(?P<per>{PER})(?!\w)')
# Ways of writing that MONEY reads in part or not at all: "2tr450k", "1trieu7tặng", "16.0", "3.0.k", "1.440", "4 củ", "70-80k".
MORE = re.compile('|'.join((
    r'(?<![\w.,])(?P<m>\d{1,2})\s*(?:tr|trieu|cu|t(?=\d{3}))\s*(?P<h>\d{2,3})\s*(?:k|ka|lua|nghin|ngan)?(?!\w)',
    r'(?<![\w.,])(?P<m1>\d{1,2})\s*(?:tr|trieu)\s*(?P<h1>\d)(?=[a-z]{2})',
    r'(?<!\w)(?<!\d[.,])(?P<cu>\d{1,2}(?:[.,]\d)?)\s*cu\s*(?P<cu5>\d)?(?!\w)',
    r'(?<!\w)(?<!\d[.,])(?P<low>[1-9]\d{0,3})\s*[-–~]\s*(?P<high>[1-9]\d{0,3})\s*(?:k|ka|lua|nghin|ngan)(?!\w)',
    r'(?<!\w)(?<!\d[.,])(?P<long>\d{1,3}(?:[.,]\d{3}){2,})(?![\w.,]\d)',
    r'(?<!\w)(?<!\d[.,])(?P<thousand>[1-9][.,]\d{3})(?:\s*(?:k|ka|lua)(?!\w)|\s*$)',
    r'(?<!\w)(?<!\d[.,])(?P<split>[1-9](?:\.[\do])*\.[0o])\.?\s*(?:k|ka|lua)(?!\w)',
    r'(?<!\w)(?<!\d[.,])(?P<tail>[1-9]\d\.[0o])(?![\w.])')))
HIDDEN_PRICE = re.compile(r'(?<![\w.,])(?:\dx\d(?!\w|\s*[x×*])|\d{1,2}tr\d?xx?(?!\w))')
LAST = re.compile(rf'(?:^|(?<=\s))(?P<n>[1-9]{O}{{1,2}}[0o5]|[1-9]{O}{{1,2}})\s*(?:$|[.!]+$|\()')
# "chân treo đèn: 100" names a price, "đèn 100" may be a model.
NOT_PRICE = re.compile(r'(?!\b(?:den|loc|bom|may|hop|tu|chan|ho|be|led|kinh)\s*:)\b(?:size|sz|dai|cao|rong|ngang|sau|day|kt|be|ho|chan|fi|phi|bom|ban|mau|ma|so|quan|q|hem|duong|den|loc|solar|xp|f|u|s|d|c|r|k|x|tu|den|hop|cho|kinh|nam|con|sl|cubic|cub|cube|led|may|tui|marine)\s*[:.]?\s*$')

SIDE = r'(?:\d[.,]\d{1,2}\s?m|\d\s?m\s?\d{0,2}|\d[.,]\d{1,2}|\d{2,3})'
SPELLED = dict(be='bé', cap='cặp', cai='cái', chiec='chiếc', bo='bộ', tui='túi', bich='bịch', goi='gói', hop='hộp', hu='hủ', cuc='cục', vien='viên', cay='cây', chau='chậu', bui='bụi', gio='giỏ', met='mét', cuon='cuộn', tam='tấm', mieng='miếng', bong='bông', ket='két')
BY = r'\s*(?:cm)?\s*(?:[x×*/.,]|-|\s)\s*'
BOX = re.compile(rf'(?<![\w.,/-])(?P<a>{SIDE}){BY}(?P<b>{SIDE}){BY}(?P<c>{SIDE})(?!\d|\s*(?:k|lua|tr|w)\b|[.,/-]\d)')
SHORT = re.compile(r'\b(?P<word>ho|be|chan|kt|bo|combo|set|kinh|size)\b(?P<gap>[^\d]{0,14})(?P<n>[3-9][2-9][3-9])(?P<n2>\s*-\s*[3-9][2-9][3-9])?(?!\w|\s*(?:k|lua|ka|xu)\b|[.,/]\d)')
CUBE = re.compile(r'\bcub(?:e|ic)?\s*(?P<n>[2-9]\d)(?!\d)')
NAMED = {'l': r'\b(?:dai|ngang|ngan|d)', 'w': r'\b(?:rong|sau|r)', 'h': r'\b(?:cao|c)'}
GLASS = re.compile(r'(?<![\w.,/])(\d{1,2})\s*(?:li|ly)(?!\w)')

CITY = 'Quận {}'
PLACES = {name: re.compile(rf'(?<!\w)(?:{words})(?!\w)') for name, words in {
    'Gò Vấp': 'go vap|gvap', 'Thủ Đức': 'thu duc|tduc', 'Bình Thạnh': 'binh thanh|bthanh', 'Tân Bình': 'tan binh|tbinh', 'Tân Phú': 'tan phu|tphu|qtan phu',
    'Bình Tân': 'binh tan|btan', 'Phú Nhuận': 'phu nhuan', 'Bình Chánh': 'binh chanh', 'Hóc Môn': 'hoc mon|hmon', 'Nhà Bè': 'nha be', 'Củ Chi': 'cu chi',
    'Bình Dương': 'binh duong|thuan an|di an|thu dau mot|tdm|tan uyen', 'Đồng Nai': 'dong nai|bien hoa|long khanh', 'Long An': 'long an|duc hoa|ben luc',
    'Vũng Tàu': 'vung tau|brvt|ba ria', 'Tây Ninh': 'tay ninh', 'Cần Thơ': 'can tho', 'Đà Nẵng': 'da nang', 'Hải Phòng': 'hai phong', 'Hải Dương': 'hai duong',
    'Nam Định': 'nam dinh', 'Bắc Ninh': 'bac ninh', 'Đà Lạt': 'da lat', 'Nha Trang': 'nha trang', 'Tiền Giang': 'tien giang|my tho', 'Huế': 'hue',
    'Hà Đông': 'ha dong', 'Cầu Giấy': 'cau giay', 'Long Biên': 'long bien', 'Hoài Đức': 'hoai duc', 'Hoàng Mai': 'hoang mai', 'Thanh Xuân': 'thanh xuan'}.items()}
WARD = re.compile(r'(?<![\w])(?:q|quan)\s?\.?\s?(1[0-2]|[1-9])(?![\w]|[.,/]\d)')


def plain_letters(text):
    """Styled letters back to normal ones: "𝐁𝐎𝐗" is "BOX". Signs such as "…" or "½" keep their form."""
    return STYLED.sub(lambda m: unicodedata.normalize('NFKC', m[0]), text)


@lru_cache(maxsize=32768)
def clean(text):
    if not isinstance(text, str):
        return text
    text = unicodedata.normalize('NFC', plain_letters(HIDDEN.sub('', text))).replace('\r\n', '\n').replace('\r', '\n')
    text = BUTTON.sub('', text)
    lines = [re.sub(r'[^\S\n]+', ' ', line).strip() for line in text.split('\n')]
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip()


def number(text):
    return int(text.replace('o', '0'))


def phones(plain):
    """(start, end, digits) of every Vietnamese mobile number, also with digits spelled as words."""
    found = []
    for m in PHONE.finditer(plain):
        digits = ''.join(DIGITS.get(t, t) for t in re.findall(DIGIT, re.sub(r'^\+?84', '0', m[0])))
        if re.fullmatch(r'0[35789]\d{8}', digits):
            found.append((m.start(), m.end(), digits))
    return found


def blank(plain, spans):
    for start, end, *_ in spans:
        plain = plain[:start]+'#'*(end-start)+plain[end:]
    return plain


def side(text):
    text = re.sub(r'\s', '', text).replace(',', '.')
    if 'm' in text:
        whole, _, rest = text.partition('m')
        return round(float(whole)*100)+(int(rest)*(10 if len(rest) == 1 else 1) if rest else 0)
    return round(float(text)*100) if '.' in text else int(text)


def boxes(plain):
    """(start, end, (length, width, height) in cm). "644" next to a tank is 60x40x40, as sellers say it."""
    found = []
    for m in BOX.finditer(plain):
        size = side(m['a']), side(m['b']), side(m['c'])
        signs = re.search(r'[x×*]', m[0])
        if not (20 <= size[0] <= 400 and all(10 <= n <= 150 for n in size[1:]) and size[1] <= 1.2*size[0]):
            continue
        # Without an x the numbers need a tank, a metre or the word for size next to them.
        if not signs and not (re.search(r'\dm', m['a']) or re.search(r'\b(?:ho|be|kt|chan|kich thuoc)\b[^\d]{0,12}$', plain[:m.start()])
                              or all(n % 5 == 0 for n in size) and re.search(r'\b(?:sieu trong|kinh|mvt|vi tinh|keo|\d+ ?li|\d+ ?ly)\b', plain)):
            continue
        found.append((m.start(), m.end(), size))
    for m in SHORT.finditer(plain):
        if any(a < m.end() and m.start('n') < b for a, b, _ in found) or re.search(r'\b(?:loc|den|bom|may|gia|q|tl|led|con)\b', m['gap']):
            continue
        for part in filter(None, (m['n'], m['n2'])):
            found.append((m.start('n'), m.end(), tuple(int(d)*10 for d in re.sub(r'\D', '', part))))
    for m in CUBE.finditer(plain):
        found.append((m.start(), m.end(), (int(m['n']),)*3))
    named = {k: re.search(rf'(?:{words})\s*:?\s*({SIDE})(?!\d)\s*(?:cm)?', plain) for k, words in NAMED.items()}
    if not found and all(named.values()):
        size = tuple(side(named[k][1]) for k in 'lwh')
        if 20 <= size[0] <= 400 and all(10 <= n <= 150 for n in size[1:]):
            found.append((min(m.start() for m in named.values()), max(m.end() for m in named.values()), size))
    return found


def asked(plain, start, end):
    first = max([m.end() for m in re.finditer(r'[?!(]|\.\s', plain[:start])] or [0])
    stop = re.search(r'[?!)]|\.\s', plain[end:])
    return bool(ASK.search(plain[first:end+(stop.end() if stop else len(plain))]))


def line_prices(shown, plain, listed, alone):
    """[(start, end, đồng, per)]. listed: the post is a price list, so a number closing a line is its price."""
    found = []

    def add(start, end, value, per='', floor=5000, high=None):
        # "1tr3xx" hides the rest, and "tại vườn 58/33c" is a house number.
        if re.match(r'x', plain[end:]) or re.match(r'\d+/\d', plain[start:end]) and re.search(r'\btai(?: [a-z]+)?\s*$', plain[:start]):
            return
        if value and floor <= value <= 200_000_000 and not any(a < end and start < b for a, b, *_ in found):
            found.append((start, end, value, re.sub(r'[a-z]+', lambda m: SPELLED.get(m[0], m[0]), per), high))
    each = lambda at: re.match(rf'\s*/\s*({PER})(?!\w)', plain[at:])
    end_of = lambda at: at+(each(at).end() if each(at) else 0)
    per_of = lambda at: each(at)[1].strip() if each(at) else ''
    for m in MORE.finditer(plain):
        whole, part = m['m'] or m['m1'], m['h'] or m['h1']
        if m['cu'] and shown[m.start():m.end()].count('ủ') == 0:     # "cũ" is old, "củ" is a million.
            continue
        value = (int(whole)*1_000_000+int(part)*10**(6-len(part)) if whole
                 else round(float(m['cu'].replace(',', '.'))*1_000_000)+int(m['cu5'] or 0)*100_000 if m['cu']
                 else int(m['low'])*1000 if m['low'] else int(re.sub(r'\D', '', m['long'])) if m['long']
                 else int(re.sub(r'\D', '', m['thousand']))*1000 if m['thousand'] else number((m['split'] or m['tail']).replace('.', ''))*1000)
        if m['low'] and (int(m['low']) >= int(m['high']) or re.search(r'\b(?:size|sz|s|u)\s*$', plain[:m.start()])):
            continue
        add(m.start(), end_of(m.end()), value, per_of(m.end()), 2000, int(m['high'])*1000 if m['high'] else None)
    for m in MONEY.finditer(plain):
        said = shown[m.start():m.end()]
        # "2 lũa" is driftwood, "4 ngăn" and "70 ngan 40" are parts of a tank, "844 k rỉ" says the tank does not leak.
        if re.search('[ũă]', said) or re.search(r'\d ?ngan$', m[0]) and re.match(r'\s*\d', plain[m.end():]) or re.search(r'\d k$', m[0]) and re.match(r'\s+[a-z]', plain[m.end():]):
            continue
        if not re.search(r'(?:\w|\d[.,])$', plain[:m.start()]) or m['word']:
            add(m.start(), end_of(m.end()), amount(m), per_of(m.end()), 2000)
    for m in EACH.finditer(plain):
        add(m.start(), m.end(), number(m['n'])*1000, m['per'].strip())
    for m in SAID.finditer(plain):
        key = next(k for k in ('n', 'n2', 'n3') if m[k])
        add(m.start(key), m.end(key), number(m[key])*1000)
    m = LAST.search(plain)
    if m and (listed or alone) and not NOT_PRICE.search(plain[:m.start('n')]) and not re.search(r'(?:^|\s)\d+\s*$|[-–~x×*/,.]\s*$', plain[:m.start('n')]):
        if listed and number(m['n']) >= listed or m.start('n') == 0 and number(m['n']) >= 50:
            add(m.start('n'), m.end('n'), number(m['n'])*1000)
    return sorted(p for p in found if not COST.search(plain[:p[0]]) and not re.search(r'\b(?:cod|ship)(?: \w+){0,2}\s*$', plain[:p[0]]) and not asked(plain, p[0], p[1]))


def money(value):
    if value >= 1_000_000:
        return f'{value/1_000_000:.3f}'.rstrip('0').rstrip('.')+'tr'
    return f'{value/1000:g}k'


def places(plain):
    found = [(m.start(), CITY.format(m[1])) for m in WARD.finditer(plain)]
    found += [(m.start(), name) for name, rule in PLACES.items() for m in rule.finditer(plain)]
    return list(dict.fromkeys(name for _, name in sorted(found)))


@lru_cache(maxsize=16384)
def _facts(text, source):
    lines = [aligned(line) for line in text.split('\n') if line.strip()]
    kind, sure = purpose.read(text, source)
    contacts, sizes, glass, prices, vague = [], [], [], [], False
    rest = []
    for shown, plain in lines:
        plain = plain.replace('₫', 'd')
        calls = phones(plain)
        contacts += [c[2] for c in calls]
        plain = blank(plain, calls)
        dims = boxes(plain)
        sizes += [d[2] for d in dims]
        glass += [int(m[1]) for m in GLASS.finditer(plain) if shown[m.start():m.end()][-1] != 'ý' and 3 <= int(m[1]) <= 25]
        rest.append((shown, blank(plain, dims)))
    if kind != 'talk' and kind != 'question':
        closing = [m for _, plain in rest if (m := LAST.search(plain)) and m.start('n') and not NOT_PRICE.search(plain[:m.start('n')])
                   and not re.search(r'(?:^|\s)\d+\s*$|[-–~x×*/,.]\s*$', plain[:m.start('n')])]
        # Smallest closing number that counts as a price. One plain price elsewhere vouches only for round hundreds.
        listed = 10 if len(closing) >= 3 else 100 if any(line_prices(s, p, 0, False) for s, p in rest) else 0
        for shown, plain in rest:
            vague |= any(m['vague'] for m in MONEY.finditer(plain)) or bool(HIDDEN_PRICE.search(plain))
            for start, end, value, per, high in line_prices(shown, plain, listed, len(rest) <= 6):
                prices.append(dict(value=value, **(dict(high=high) if high else {}), per=per, written=shown[start:end].strip(), line=shown.strip()[:200]))
    whole = ' '.join(plain for _, plain in rest)
    issues = [name for name, on in (
        ('no_text', not re.search(r'\w', text)), ('cut', bool(CUT.search(text))),
        ('thin', bool(re.search(r'\w', text)) and len(re.findall(r'\w+', text)) < 4),
        ('hidden_price', vague and not prices), ('no_price', kind == 'offer' and not prices and not vague)) if on]
    boxed = [dict(l=l, w=w, h=h) for l, w, h in dict.fromkeys(sizes)]
    return json.dumps(dict(v=VERSION, kind=kind, sure=sure, prices=prices, sizes=boxed, glass=list(dict.fromkeys(glass)),
                           region=zone(text), places=places(whole), phones=list(dict.fromkeys(contacts)), issues=issues), ensure_ascii=False)


def tidy(row):
    """A copy with clean text only. The original wording stays in raw_text."""
    text = clean(row.get('text'))
    result = dict(row)
    if 'text' in row:
        result['text'] = text
    if text != row.get('text') and not row.get('raw_text'):
        result['raw_text'] = row['text']
    if row.get('comments'):
        result['comments'] = [dict(c, text=clean(c['text'])) if isinstance(c, dict) and c.get('text') else c for c in row['comments']]
    if CUT.search(text or ''):
        result['truncated'] = True
    return result


def refine(row):
    """A copy with clean text and current facts. Running it again changes nothing."""
    result = tidy(row)
    text = result.get('text')
    if (row.get('facts') or {}).get('v') != VERSION or text != row.get('text'):
        result['facts'] = json.loads(_facts(text or '', row.get('source') or ''))
    return result


# Facts saved by older rules are read again from the text.
VERSION = hashlib.sha256(b''.join(p.read_bytes() for p in (
    Path(__file__), Path(__file__).with_name('fishprices.py'), Path(__file__).with_name('leads.py'), Path(purpose.__file__), purpose.MODEL_PATH))).hexdigest()[:10]
