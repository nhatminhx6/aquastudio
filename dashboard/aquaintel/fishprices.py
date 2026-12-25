"""Fish prices as sellers write them.

Facebook hides posts with plain prices, so "600k" becomes "6.0.0", "5 xị", "5OOk" or a bare "600", and most
prices cover a whole lot ("9 ali thái 300k"). Every row keeps the seller's words, the amount in đồng and how
many fish it buys. Amounts that hide digits ("3xx", "2@@") are never guessed.
"""
import re
from .classification import PATTERNS
from .classification.context import DROP, STRONG, aligned, spelled, tanks, weigh

UNNAMED = 'Chưa nhận diện'
ANY = 'Nhiều dòng'
# Fish that really sell for a few thousand đồng each. For others "3k" is slang for something else.
CHEAP = {'Cá mún', 'Neon', 'Cá bảy màu', 'Cá diếc', 'Tetra', 'Cá tam giác', 'Cá kiếm', 'Mắt đèn', 'Cá ngựa vằn',
         'Cá cắt kéo', 'Sóc đầu đỏ', 'Cá két', 'Cá tứ vân', 'Cá hồng kim', 'Cầu vồng', 'Cá betta', 'Otocinclus'}
FISH = r'(?:con|c|e|em|be|pe|bon|chau|chu|kett?|ket|b)'
PAIR = r'(?:cap)'
UNIT = rf'(?:{FISH}|{PAIR})'
D = r'[\do]'
MONEY = re.compile('|'.join((
    r'(?P<vague>\d+\s*[x@][x@]+|\d+(?:\.x){2,}|\d+@|\d+xx+k?)',
    rf'(?P<dots>[1-9](?:\.{D})?\.{D}\.[05o]|[1-9]-0-0)(?![\w-]|\.\w)(?:\s*(?:k|lua|ka)\b)?',
    r'(?P<xi>\d{1,2})\s*xi\s*(?P<xi5>\d)?(?!\w)',
    r'(?P<cheo>\d{1,2})\s*cheo\s*(?P<cheo5>\d)?(?!\w)',
    r'(?P<dong>\d)\s*d\s*(?P<dong1>\d)(?!\w)',
    r'(?P<tr>\d+(?:[.,]\d+)?)\s*(?:tr|trieu)\s*(?P<tr5>\d)?(?!\w)',
    r'(?P<word>mot|hai|ba|bon|nam|sau|bay|tam|chin)\s+tram(?:\s*(?:nghin|ngan|ka|k|lua|xu))(?=\d|\W|$|con\b)',
    rf'(?P<k>[1-9](?:{D}{{0,4}}|{D}*[.,]\d))\s*(?:k|ka|xu|lua|nghin|ngan|kmc|canh(?=\s*(?:$|/)))(?!\w)',
    r'(?P<full>\d{1,3}(?:[.,]000)+)\s*(?:d|vnd|dong)?(?![\w.,])',
)))
WORDS = dict(mot=1, hai=2, ba=3, bon=4, nam=5, sau=6, bay=7, tam=8, chin=9)
# A bare number is a price only where nothing else could stand.
BARE = re.compile(
    r'\(\s*(?P<paren>[1-9]\d{1,3})\s*(?=\)|\d+\s*(?:con|cap)\b)'
    rf'|(?<![\w.,/-])(?P<per>[1-9]\d{{1,3}})\s*(?=/\s*(?:1(?![\d\w])|\d{{0,2}}\s*{UNIT}(?!\w))(?!\s*/))'
    rf'|(?:(?:\bgia|\bcan\s*[-–]|(?<!\d)/)\s*|[:=]\s*(?=\d+\s*(?:$|[(,.;])))(?P<after>[1-9]\d{{1,3}})(?!\s*(?:cm|w|l|kg|g|{UNIT}|ngon|thang|ngay|%|/|-)(?!\w)|[\w.,]*\d)'
    r'|(?<![\w,/x-])(?<!\d\.)(?P<last>[1-9]\d{1,2}0|[1-9]0|99|\d{2}5)(?=\s*(?:$|\.{2,}|\.\s*$|,\s|\(|hcm\b|hn\b|sg\b|ca boi|ca tai|\d thang))')
# How many the price buys, written after it: "/1", "/30b", "/ 2 bé", "1 cặp", "3 con", "bé".
PER = re.compile(rf'\s*/\s*(?P<n>\d+)?\s*(?P<u>{UNIT})?(?!\w)|\s+(?P<n2>\d+)\s*(?P<u2>con|cap)(?=\s*\))|\s*-\s*(?P<n3>\d+)\s*(?P<u4>be|con)\b|\s*(?P<u3>be|con)(?=\s*$)')
COUNT = re.compile(rf'(?<![\w.,/-])(?P<n>\d{{1,3}})\s*(?P<u>{UNIT})(?!\w)|(?P<pair>\bcap)\b')
COST = re.compile(r'\b(?:ship|(?<!chau )phi|cuoc|van chuyen|coc|giam|fix|bot|tang|khoi diem|bu)\s*(?:[a-z]+\s+)?[:=+]?\s*$')
# Words that describe a lot without naming a fish: "30 bé lớn hơn", "combo lộn xộn 40 bé".
PLAIN_WORDS = re.compile(r'\b(?:con|be|e|em|c|cap|chu|chau|lon|nho|hon|vua|xon|combo|nguyen|bay|dan|bot|ca|tat|le|gia|chi|size|sz|ban|nhanh|can|de|trong|mai|ngon|cm|hoac|thang|lay|het)\b|[^a-z]|\b[a-z]\b')
ASK = re.compile(r'\?|\b(?:bao nhieu|bao nhiu|nhieu tien|gio duoc bn|hop ly k|gia sao|xin gia|hoi gia|mua ve|minh mua|em mua|e mua)\b')
BUY = re.compile(r'\b(?:can|e|em)\s*\(?\s*\+|\b(?:tim|can mua|can kiem|e kiem|em kiem|muon mua|thu mua)\b')
SIZES = (
    re.compile(r'\(\s*(\d{1,2}\s*-\s*\d{1,2})\s*\)()'),
    re.compile(r'\b(?:size|sz|s|u)\s*[:=]?\s*(\d{1,2}(?:[.,]5)?(?:(?:\s*[-–~/>]\s*|\s*,\s*|\s+)\d{1,2}(?:[.,]5)?(?!\s*(?:con|c|be|e|ngon|size|sz)\b)(?![\dx@])){0,2}\+?)(?!\d|\s*pro)\s*(cm|ngon|n\b)?'),
    re.compile(r'(?<![\w.,])(\d(?:[.,]5)?(?:\s*[-–~>]\s*\d(?:[.,]5)?)?)\s*(ngon(?:\s+ruoi)?|n)(?!\w)'),
    re.compile(r'(?<![\w.,])(\d{1,2}(?:[.,]5)?(?:\s*[-–~/]\s*\d{1,2})?)\s*(cm)(?!\w)'),
    re.compile(r'(?<=[a-z])\s+(\d{1,2}\s*-\s*\d{1,2}|\d{1,2}\+)(?=\s)(?!\s*(?:con|be|em|e|bai|cap)\b)()'),
)


def amount(m):
    """Đồng, or None when the seller hid digits."""
    g = m.groupdict()
    digits = lambda s: int(re.sub(r'\D', '', s.replace('o', '0')))
    if g['vague']:
        return None
    if g['dots']:
        return digits(g['dots'])*1000
    if g['xi']:
        return int(g['xi'])*100_000+int(g['xi5'] or 0)*10_000
    if g['cheo']:
        return int(g['cheo'])*1_000_000+int(g['cheo5'] or 0)*100_000
    if g['dong']:
        return int(g['dong'])*1_000_000+int(g['dong1'])*100_000
    if g['tr']:
        return round(float(g['tr'].replace(',', '.'))*1_000_000)+int(g['tr5'] or 0)*100_000
    if g['word']:
        return WORDS[g['word']]*100_000
    if g['k']:
        return round(float(g['k'].replace('o', '0').replace(',', '.'))*1000)
    return digits(g['full'])


def mentions(plain, shown):
    """Fish and other goods on a line, in order: (start, end, fish name or None, words)."""
    hits = [(cat, name, m) for cat, name, pattern in PATTERNS for m in pattern.finditer(plain)]
    found = {}
    for cat, name, m in hits:
        if any(o.start() <= m.start() and m.end() <= o.end() and len(o[0]) > len(m[0])
               and spelled(o[0], shown[o.start():o.end()], plain[o.end():]) for _, _, o in hits):
            continue
        weight = weigh(cat, name, m[0], m, plain, shown)
        if re.search(r'\btang\s*(?:kem|them|luon)?\s*\d*\s*(?:con|be|em|e)?\s*$', plain[:m.start()]):
            continue
        if weight == DROP or cat != 'fish' and weight != STRONG:
            continue
        if cat == 'fish' or m.start() not in found:
            found[m.start()] = m.start(), m.end(), name if cat == 'fish' else None, shown[m.start():m.end()]
    out = sorted(found.values())
    if not any(x[2] for x in out) and any(w == STRONG for _, _, w in tanks(plain, shown, plain)):
        out.append((0, 0, None, 'hồ'))
    # "tambra longfin" after "mi đêm" describes the same fish.
    merged = []
    for item in out:
        if merged and item[2] and merged[-1][2] and not re.search(r'[\d,+&;]|\bva\b', plain[merged[-1][1]:item[0]]) and item[0]-merged[-1][1] <= 2:
            last = merged[-1]
            merged[-1] = last[0], item[1], last[2], shown[last[0]:item[1]]
        else:
            merged.append(item)
    return merged


def prices(plain):
    """(start, end, đồng or None, written number is bare) for every price on a line."""
    found = [(m.start(), m.end(), amount(m), False) for m in MONEY.finditer(plain)
             if (not re.search(r'[\w.,]$', plain[:m.start()]) or m['word'])
             and not (m['k'] and re.search(r'\d\s*[-–~]\s*$', plain[:m.start()]))]      # "3-5k" is a range.
    for m in BARE.finditer(plain):
        kind = next(k for k in ('paren', 'per', 'after', 'last') if m[k])
        start, end = m.span(kind)
        before = plain[:start]
        if any(a < end and start < b for a, b, *_ in found):
            continue
        if re.search(r'\b(?:size|sz|s|u|quan|q|kt|dai|cao|rong|ngang|cu|cub|ho|bể|so|duong|hem|sai|tren|hon|tam|khoang)\s*:?\s*$', before):
            continue
        if kind == 'last' and (re.search(r'\d\s*[-–~/x,]\s*$', before) or int(m[kind]) < 100
                               and re.search(r'\b(?:size|sz|u|s)\s*[\d\s,.-]*$', before)):
            continue
        found.append((start, end, int(m[kind])*1000, True))
    return sorted(found)


def size_of(text):
    for pattern in SIZES:
        m = pattern.search(text)
        if m:
            unit = {'n': 'ngón', 'ngon': 'ngón', 'ngon ruoi': 'ngón rưỡi'}.get(re.sub(r'\s+', ' ', m[2] or ''), m[2] or '')
            number = re.sub(r'\s*([-–~/>])\s*', '-', m[1]).strip()
            if number in ('56', '67', '78', '89') and not unit:     # "sz 78" is 7 to 8 cm.
                number = '-'.join(number)
            return (number+' '+unit).strip()
    return '—'


def count_of(segment, first):
    """How many fish the words before a price offer."""
    clean = re.sub(r'\b(?:size|sz|s|u)\s*[:=]?\s*[\d.,~–> /+-]+|\d+(?:[.,]5)?\s*(?:[-–~>]\s*\d+(?:[.,]5)?\s*)?(?:ngon|cm)\b',
                   lambda m: ' '*len(m[0]), segment)
    # "4 ranchu", "13 em mi đêm", "5ali": the number stands right before the name.
    m = re.search(r'(?:^|[^\w.,/]|\D(?=\d+$))(\d{1,3})\s*(?:ca\s+|chu\s+|be\s+)?$', clean[:first]) if first is not None else None
    if m and not re.search(r'\b(?:q|quan|size|sz)\s*$', clean[:m.start(1)]):
        return int(m[1]), 'con'
    m = COUNT.search(clean)
    if m and not re.match(r'\s*nay\b', clean[m.end():]):   # "2 bé này: A 800, B 400" prices each one.
        return (int(m['n']), 'cặp' if m['u'] == 'cap' else 'con') if m['n'] else (1, 'cặp')
    return None, ''


def asked(plain, begin, end):
    """The sentence around the price is a question or a past purchase."""
    first = max([m.end() for m in re.finditer(r'[?!(]|\.\s', plain[:begin])] or [0])
    stop = re.search(r'[?!)]|\.\s', plain[end:])
    return bool(ASK.search(plain[first:end+(stop.end() if stop else len(plain))]))


def other_item(segment):
    """"3 chuột mã thiên" starts a new product even when the dictionary does not know it."""
    m = re.match(rf'\W*(?:\d+\s*(?:{UNIT}\s+)?|cap\s+)([a-z][a-z ]*)', segment)
    return bool(m and re.search(r'[a-z]{3}', PLAIN_WORDS.sub(' ', m[1])))


def read(text, source):
    lines, rows = [], []
    for original in (text or '').splitlines():
        shown, plain = aligned(original)
        for word in re.finditer(r'(?<!\w)(?:chậu|bể)(?!\w)', shown):  # "2 chậu" is not "2 cháu", "bể" is not "bé"
            plain = plain[:word.start()]+shown[word.start():word.end()]+plain[word.end():]
        # Extraction joins lines: "một trăm ka30 bé", "3 ngón 4004 thần tiên", "13c)1kell".
        joined = re.search(r'(?<=\btram ka)(?=\d)|(?<=\btram ka)(?=[a-z]{3})|(?<=[1-9]00)(?=\d\s+[a-z]{4})', plain)
        while joined and joined.start():
            at = joined.start()
            lines.append((shown[:at].strip(), plain[:at].strip(), original))
            shown, plain = shown[at:], plain[at:]
            joined = re.search(r'(?<=\btram ka)(?=[\da-z])|(?<=[1-9]00)(?=\d\s+[a-z]{4})', plain)
        if plain.strip():
            indent = len(plain)-len(plain.lstrip())
            lines.append((shown[indent:].rstrip(), plain[indent:].rstrip(), original))
    comment = source != 'Bài'
    if comment:
        lines = lines[:1]
    everything = [g for s, p, _ in lines for g in mentions(p, s) if g[2]]
    only = everything[0] if len({g[2] for g in everything}) == 1 else None
    heading = None      # "oranda lụa:" names the sizes and prices listed under it.
    carried = None      # Fish named on earlier lines that have no price yet.
    buying = any(BUY.search(p) for _, p, _ in lines[:1])
    for shown, plain, original in lines:
        here, costs = mentions(plain, shown), prices(plain)
        if BUY.search(plain) and not re.search(r'\b(?:can|e|em)\s*\(?\s*[-–]', plain) or buying and not here:
            continue
        start, last = 0, None
        for begin, end, value, bare in costs:
            segment = plain[start:begin]
            if asked(plain, begin, end):
                start, carried = end, None
                continue
            if COST.search(segment) or value is None:
                start = end
                carried = None
                continue
            goods = [g for g in here if start <= g[0] < begin]
            fish = [g for g in goods if g[2]]
            per = PER.match(plain, end)
            stop = per.end() if per else end
            words, offset = segment, start
            if goods and not fish or len(goods) > len(fish) and any(not g[2] for g in goods):
                start, last = stop, None
                carried = None
                continue
            if not fish and last and per:
                fish, words = last, segment             # "lẻ 33/1, tất 30k/1"
            elif not fish and heading and re.match(r'[\s-]*\d[\d.,>~ -]*(?:ngon|cm)', segment):
                fish = heading
            elif not fish and carried and not comment and not other_item(segment):
                words = ' | '.join((carried[1], segment))
                fish = carried[0]
            elif not fish and (comment or not (per and (per['n'] or per['n2'] or per['n3'] or per['u'])
                                               or COUNT.search(segment)) or re.search(r'[a-z]{4}', re.sub(rf'\b{UNIT}\b|\b(?:nhanh|nguyen|bay|gia|combo|can|lon|nho|trang|xa)\b', '', segment))):
                start = stop
                continue
            if not fish and only and not comment and not PLAIN_WORDS.sub('', segment).strip():
                fish = [only]
            names = list(dict.fromkeys(g[2] for g in fish))
            if comment and (bare or not names):
                start = stop
                continue
            floor = 2000 if names and all(n in CHEAP for n in names) else 10_000
            if value < floor or value > 200_000_000:
                start = stop
                continue
            first = fish[0][0]-offset if fish and fish[0] in goods else words.find(aligned(fish[0][3])[1]) if fish else None
            if per:
                number = per['n'] or per['n2'] or per['n3']
                unit = 'cặp' if 'cap' in (per['u'], per['u2']) else 'con'
                amount_of = int(number) if number else 1
            else:
                amount_of, unit = count_of(words, first)
                total = re.search(r'\bca\s+(\d{1,3})\s*(?:con|be|em|e)?\s*$', words)
                if total:
                    amount_of, unit = int(total[1]), 'con'
                elif len(names) > 1:
                    amount_of, unit = (amount_of, unit) if COUNT.search(words) else (None, '')
            if not amount_of:
                amount_of, unit = None, ''
            after = plain[stop:] if not [c for c in costs if c[0] >= stop] else ''
            size = size_of(words[max(first or 0, 0):])
            if size == '—':
                size = size_of(words)
            if size == '—' and not [g for g in here if g[0] >= stop]:
                size = size_of(after)
            if size == '—' and only and not rows and len(costs) == 1:
                written = {s for s in (size_of(p) for _, p, _ in lines) if s != '—'}
                size = written.pop() if len(written) == 1 else '—'
            notes = []
            if bare:
                notes.append('giá viết tắt')
            if amount_of and amount_of > 1:
                notes.append(f'cả {amount_of} {unit}')
            elif not amount_of:
                notes.append('chưa rõ mấy con')
            each = round(value/amount_of) if amount_of and len(names) < 2 else None
            title = ', '.join(dict.fromkeys(g[3].removeprefix('con ') for g in fish)) or UNNAMED
            rows.append({'Dòng': title, 'Nhóm': names[0] if len(names) == 1 else ANY if names else UNNAMED,
                         'Size': size, 'Giá gốc': shown[begin:stop].strip(), 'Nguồn': source,
                         'Ghi chú': 'Tự lọc · '+(' · '.join(notes) or 'giá mỗi '+unit), 'Dòng ghi giá': original.strip(),
                         'Giá số': value, 'Số lượng': amount_of, 'Đơn vị': unit, 'Đơn giá': each})
            start, last, carried = stop, fish, None
        rest = [g for g in here if g[0] >= start]
        if rest or not costs:
            fish = [g for g in rest if g[2]]
            if fish and len(fish) == len(rest):
                if carried:
                    carried = carried[0]+fish, carried[1]+' | '+plain[start:]
                else:
                    carried = fish, plain[start:]
            elif rest:
                carried = None
            elif carried:
                carried = carried[0], carried[1]+' | '+plain
        if here:
            named = here[-1]
            heading = [named] if named[2] and re.match(r'[a-z ]{0,12}:[\s-]*\d[\d.,>~ -]*(?:ngon|cm)', plain[named[1]:]) else None
    return rows


def fish_quotes(row, comments=True):
    """Every fish price in a post. Call it only for posts that offer fish."""
    found = read(row.get('text'), 'Bài')
    for comment in (row.get('comments') or []) if comments else []:
        found += read(comment.get('text'), 'Bình luận')
    return found
