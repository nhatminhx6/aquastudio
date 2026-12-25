"""Which goods a post is about, as opposed to things it only mentions.

"Đèn kèm chân inox" sells a lamp, "lũa hợp bể 1m2" sells wood, "decor hồ cá" sells an ornament: none
of them sells a tank. Every hit gets a weight: STRONG for goods, WEAK for a passing mention that only
counts when the post names nothing else, DROP for something that is never the subject.
"""
import re
import unicodedata
from ..prices import fold

DROP, WEAK, STRONG = 0, 1, 2

# Dropping accents merges unrelated words. These are the spellings that really mean the product.
# Tone marks hỏi and ngã are often swapped, so they count as one.
ACCENTS = {
    'lua': 'lũa', 'den': 'đèn dèn đén', 'loc': 'lọc', 'bom': 'bơm', 'suoi': 'sưởi sửi sưỡi sửơi', 'sui': 'sủi',
    'cam': 'cám', 'reu': 'rêu', 'ray': 'ráy', 'tep': 'tép', 'beo': 'bèo', 'chum': 'chum', 'quat': 'quạt',
    'tu van': 'tứ vân', 'canh buom': 'cánh buồm', 'cau vong': 'cầu vồng|cầu vòng|câu vồng', 'ca ho': 'cá hổ',
    'ca loc': 'cá lóc', 'be ca': 'bể cá', 'ho ca': 'hồ cá', 'be duc': 'bể đúc', 'be kinh': 'bể kính', 'hang ca': 'hang cá',
    'la kho': 'lá khô', 'phan nen': 'phân nền', 'phan nuoc': 'phân nước', 'mi an': 'mi ấn', 'ali': 'ali', 'caca': 'caca',
    'con dia': 'con dĩa|con đĩa', 'mat den': 'mắt đèn', 'ca ket': 'cá két', 'canh tha': 'cành thả', 'canh treo': 'cành treo',
    'la han': 'la hán|la hản|là hán', 'can thang': 'cần thăng', 'hong vi': 'hồng vĩ|hồng vị', 'cam ca': 'cám cá', 'da via': 'đá vỉa',
    'vien da': 'viên đá', 'oc vang': 'ốc vàng', 'loc bong': 'lóc bông', 'bong loc': 'bông lọc', 'ca vang': 'cá vàng',
    'ca chep': 'cá chép', 'ca rong': 'cá rồng', 'nap ho': 'nắp hồ', 'tu ho': 'tủ hồ', 'ke ho': 'kệ hồ', 'chan ho': 'chân hồ',
    'mo hinh': 'mô hình', 'tai tuong': 'tai tượng', 'he thang': 'hẹ thẳng', 'bong dem': 'bóng đêm', 'cat keo': 'cắt kéo',
    'cat': 'cát', 'san': 'sạn', 'boi': 'bối', 'be rong': 'bé rồng', 'oc gi': 'ốc gì',
    'trung trang': 'trùng trắng', 'trung vang': 'trùng vàng', 'trung chi': 'trùng chỉ', 'trung huyet': 'trùng huyết',
    'rong xanh': 'rồng xanh', 'rong vang': 'rồng vàng', 'rong tim': 'rồng tím', 'mui do': 'mũi đỏ',
}
# Bare words that are common in unaccented slang ("lua" is money, "suoi" is a stream).
NEEDS_ACCENT = {'lua', 'cam', 'sui', 'suoi', 'beo', 'tep', 'ray', 'chum', 'tu van', 'hang ca', 'caca', 'mui do', 'can thang', 'cat', 'san', 'boi', 'oc gi'}
CUE = {'lua': r'\s+(?:kst|kim sa|ong|linh sam|thuy sinh|go|hop|nguyen|cang|cam xe)\b', 'suoi': r'\s*\d+\s*w\b', 'caca': '',
       'sui': r'\s*(?:oxi|oxy|\d)', 'tep': r'\s+(?:mau|do|canh)\b'}


def tone(word):
    """Letters, and the accents of each word. Hỏi equals ngã, and the vowel that carries a mark is ignored."""
    parts = unicodedata.normalize('NFD', word.lower().replace('đ', 'd\u0335')).replace('\u0303', '\u0309').split()
    return (' '.join(''.join(c for c in w if not unicodedata.combining(c)) for w in parts),
            [''.join(sorted(c for c in w if unicodedata.combining(c))) for w in parts])


SPELLED = {k: [tone(w) for w in (v.split('|') if ' ' in k else v.split())] for k, v in ACCENTS.items()}


def aligned(text):
    """Return the readable line and its unaccented copy, position for position."""
    shown, plain = [], []
    for c in re.sub(r'(?<=[^\W\d_])@(?=[^\W\d_])', 'a', unicodedata.normalize('NFKC', text or '').lower()):
        if unicodedata.category(c) == 'Cf':
            continue
        f = fold(c)
        if f:
            shown.append(c)
            plain.append(f[0])
    shown, plain = ''.join(shown), ''.join(plain)
    # Sellers split words to get past Facebook: "l.ọ.c", "c...á", "m.u.a".
    dotted = re.compile(r'(?<![\w.])(?:[^\W\d_]\.+)+[^\W\d_]{1,3}(?!\w)')
    out_s, out_p, last = [], [], 0
    for m in dotted.finditer(plain):
        out_s += [shown[last:m.start()], shown[m.start():m.end()].replace('.', '')]
        out_p += [plain[last:m.start()], plain[m.start():m.end()].replace('.', '')]
        last = m.end()
    return ''.join(out_s) + shown[last:], ''.join(out_p) + plain[last:]


def spelled(token, shown, after):
    """The accents, when written, must be those of the product."""
    if token not in SPELLED:
        return True
    actual = tone(shown)
    if not any(actual[1]):
        if token not in NEEDS_ACCENT or [actual] == SPELLED[token]:
            return True
        return token in CUE and re.match(CUE[token], after) is not None
    return actual in SPELLED[token]


FEW = r'(?:(?:nhieu|cac|mot|moi|loai|nhung|chiec|cai|con|may|dong|ca|be|ho|kt|size|cu|2|3)\s+){0,3}'
# "không đèn", "ko pass tủ", "không gồm lũa".
NOT = re.compile(r'(?<!\d)(?<!\d\s)\b(?:khong|ko|k|kh|hok|chang|chua co)\s+(?:(?:bay|co|kem|bao gom|gom|ban|pass|can|kinh|mut)\s+)?$')
# "hợp bể", "dành cho betta", "trang trí hồ".
FOR = re.compile(r'\b(?:cho|hop|hop voi|phu hop|phu hop voi|danh cho|thich hop|trang tri|decor|deco|setup|set up|set|lam sach|'
                 r'sat khuan|trong|vao|ghep voi|noi|mau|giong|thay|bo sung|nuoi|choi|xem|tha|tha dan)\s+'+FEW+'$')
ON = re.compile(r'\b(?:bam|bam tren|mat kinh|do luc truoc|ngu cho|doi sang|qua trong)\b[^.!?;|+]{0,30}$')
GIFT = re.compile(r'\b(?:tang|tang kem|tang them|tang luon)\s+(?:(?:hu|bich|tui|goi|it|them|luon|1|2|may)\s+)*$')
# A filter filled with media sells a filter.
FILLED = re.compile(r'\b(?:full|kem|san|co san|day du|voi|bao gom|gom|full bo)\s+(?:\w+\s+)?$')
GEAR = re.compile(r'\b(?:den|t8|t5 ho|xml|mayin|(?<!mau )(?<!anh )cam|thuc an|thuoc|tay giun|loc|bom|tranh|sui)\b')
WOOD = re.compile(r'\b(?:lũa|gỗ|cành|nguyên khối|hợp bể|kst|cặp đôn)\b')
SEP = re.compile(r'[,;+|•●►/]|\s[-–]\s|\.\s')


def weigh(cat, name, token, m, plain, shown):
    """How much one dictionary hit says about what the post offers."""
    before, after = plain[:m.start()], plain[m.end():]
    if not spelled(token, shown[m.start():m.end()], after) or NOT.search(before):
        return DROP
    segment = SEP.split(before)[-1]
    if before.endswith('#'):
        return WEAK
    if cat == 'equipment':
        if token == 'den' and (re.search(r'\b(?:mat|bat|xau hay)\s+$', before) or shown[:m.start()].endswith('trụ ')
                               or re.match(r'\s+lo\b', after)):
            return DROP
        if token == 'loc' and (re.search(r'\b(?:chon|tuyen|da|tu|trang|vo)\s+$', before) and not re.search(r'\bvo\s+$', before)
                               or re.match(r'\s+(?:rua|sach|lua)\b', after)):
            return DROP
        if token in ('tao song', 'quat', 't8') and re.match(r'\s*[đd]\d', after):
            return DROP
        # "layout ... bơm" is a pump, "bơm nước thả cá" is what the buyer does.
        if token in ('bom', 'bom nuoc') and re.match(r'\s+(?:nuoc )?(?:tha ca|la choi|vao|day)\b', after):
            return DROP
        if token == 'may set' or name == 'Đèn' and re.search(r'\bco\s+$', before):
            return WEAK
        if token == 'loc' and re.search(r'\bhop\s+$', before) and re.search(r'\btang\b', segment):
            return WEAK
        if name in ('Bộ lọc', 'Đèn', 'Thiết bị khác') and FOR.search(before) and not re.search(r'\bcho\s+$', before):
            return WEAK
    if cat == 'consumables':
        if token == 'thuc an' and re.match(r'\s+(?:thua|noi|cua)\b', after):
            return DROP
        if token == 'cam' and re.match(r'\s+on\b', after):
            return DROP
        if token == 'prime' and re.search(r'optimus\s+$', before):
            return DROP
        if name == 'Thức ăn' and re.search(r'(?<!thuc )(?<!do )\ban\b[^.!?]{0,40}$', before):
            return WEAK
        if name == 'Thức ăn' and (re.search(r'\b(?:thuan|an|theo|tam|bang|het)\s+$', before) or GIFT.search(before)
                                  or re.search(r'\btang (?:\w+ )?$', before)):
            return WEAK
    if cat == 'plants':
        if name == 'Rêu' and token == 'reu' and (
                re.search(r'\b(?:chui|an|diet|sach|xu ly|don|tri|cap|co|cao|bam|day|bi|nhieu|loai|rong|do|het|ray \w+)\s+$', before)
                or re.match(r'\s+(?:tao|hai|toc|chum|bam|va kinh|nay)\b', after)):
            return DROP
        if token == 'beo' and re.search(r'\b(?:lk|lua|gia)\s+$', before):
            return DROP
    if cat == 'materials':
        if token == 'layout' and re.search(r'\b(?:diem|len|lam|setup)\s+$', before):
            return WEAK
        if token == 'chum' and re.match(r'\s+(?:den|de)\b', after):
            return DROP
        if token == 'cat' and (re.match(r'\s+(?:lai|keo|tuong)\b', after) or re.search(r'\b(?:ben|bau|sa tung)\s+$', before)):
            return DROP
        if token in ('cat', 'san') and re.search(r'\b(?:nen|qua|phu)\s+$', before):
            return DROP
        if name == 'Vật liệu lọc' and FILLED.search(before):
            return WEAK
        if name in ('Nền / cát', 'Đá', 'Đồ trang trí') and re.search(r'\b(?:trai|choi|lam|tren)\s+$', before):
            return WEAK
    if cat == 'fish':
        if token in ('cau vong', 'canh buom', 'tam giac', 'but chi', 'neon', 'phuong hoang') and (
                WOOD.search(shown) or re.search(r'\b(?:den|led|mau|hinh|dang|kieu)\s+(?:\w+\s+)?$', before)
                or re.match(r'\s+(?:led|light|trang tri|hop be|gan ho)\b', after)):
            return DROP
        if token == 'tu van' and re.match(r'\s+chuyen\b', after):
            return DROP
        if re.search(r'\bfom\s+$', before) or token == 'boi' and re.match(r'\s+(?:gach|canh|roi)\b', after):
            return DROP
        # "đèn tăng màu cá vàng" and "cám cá chép": the fish only says what the goods are for.
        if GEAR.search(segment) or re.search(r'\b(?:len|tang|cho) mau\b[^.!?;]{0,30}$', before):
            return WEAK
        if token in ('ca rong', 'rong vang') and re.search(r'\bvay\s+$', before):
            return DROP
        if re.search(r'\b(?:thay|dung|voi) (?:\w+ )?$', before) and re.search(r'\bca\s+$', before):
            return WEAK
    if token == 'tep' and (FOR.search(before) or re.search(r'\b(?:ho|be|choi|chu)\s+$', before)):
        return DROP
    if cat == 'fish' and re.search(r'\bnuoi\b[^.!?;]{0,30}$', before):
        return WEAK
    if cat in ('fish', 'invertebrates') and re.search(r'\b(?:ho|be|chau)\s+$', before):
        return WEAK
    if ON.search(before) or GIFT.search(before) and cat != 'invertebrates':
        return WEAK
    if FOR.search(before) and not (cat in ('equipment', 'materials') and re.search(r'\bcho\s+$', before)):
        return WEAK
    return STRONG


# --- Tanks -----------------------------------------------------------------------------------------

DIMS = (r'(?:\d{6}\b|\d{3}\b(?!\s*(?:k|ka|lit|l|w|c|con)\b|[.,]\d{3})'                          # hồ 844
        r'|\d{1,3}\s*(?:cm|m\d*)?\s*[x×*\-/.,:+ ]\s*\d{1,3}\s*(?:cm)?\s*[x×*\-/., ]\s*\d{1,3}'  # 80x40x40, 1m2-60-60
        r'|\d\s*m\s*\d*\b|\d{2,3}\s*(?:cm|phan)\b|(?:d|dai|ngang|ngan|cao|rong|kich thuoc|kt|size|tron|tru)\s*:?\s*\d)')
SIZED = re.compile(r'(?:\s*[:=(\-]?\s*(?!(?:cho|hop|da|dang|vao|len|duoc|de)\b)[a-z]+\.?){0,3}?\s*[:=(\-]?\s*'+DIMS)
GLASS = re.compile(r'\b\d{1,2}\s*(?:li|ly)\b(?!\s*thanh)|\bsieu trong\b|\bmvt\b|\bkieng\b|\bmai vi tinh\b|\b[td]\d{1,2}\s*d\d{1,2}\b|\bcuong luc\b')
BARE = re.compile(r'(?<![\w.,])(?:\d\s*m\s*\d{0,3}|\d{2,3}|\d(?=\s*[x×*\-/., ]\s*[1-9]\s*[x×*\-/., ]\s*[1-9](?!\d)))\s*[x×*\-/., ]\s*\d{1,3}(?:[.,]\d)?\s*[x×*\-/., ]\s*\d{1,3}(?:[.,]\d)?(?![\d.,]*\d|\s*(?:k|ka|tr)\b)'
                  r'|(?<![\w.,])1\d{2}\s?[4-8]\d[4-8]\d(?!\d)|(?<![\w.,])(?:[4-9]\d){3}(?!\d)|(?<![\w.,])[3-9][2-7][2-7](?=\s+\d{1,2}\s*(?:li|ly)\b)')
# "bộ 844", "tìm 433": height, width and depth in decimetres.
SET = re.compile(r'\b(?:bo|tim|full|compo?)\s+[3-9][2-7][2-7]\b(?!\s*(?:k|w|l|con|cap)\b|[.,]\d)')
SIDES = re.compile(r'\b(?:cao|dai|ngang|ngan|rong|sau)\s*:?\s*\d')
WORD = re.compile(r'(?<!\w)(?:ho|be|tank)(?!\w)')
KIND = re.compile(r'\s+(?:kinh|duc|cubic|cu bic|cupic|cnm|cong nghe|op|nang day|tru|tran|vach|composite|pom|sen|xop|loc|ban can|chua qua|gia re|full|luon chan)\b|\s*\+')
PLAIN = re.compile(r'\s+(?:ca|thuy sinh|canh|nho|lon|mini|betta|beta|tep|cu|moi|nhu hinh|nay|do)\b')
TRADE = re.compile(r'(?:\b(?:ban|pass|passs+|pas|thanh ly|thanh li|thanhli|tly|tli|tl|ly thanh|li thanh|can|tim|mua|kiem|bay|tru|nhan lam|nhan len|'
                   r'chia|share|combo|\d*bo|dan|gian|du|tang|duy nhat|thiet ke|xa|gl|giao luu|ban le|san|chot|khach lay|ai co|co ai)\b|[(\s](?:\+|-|–)\s*\)?|^\s*[-+–•●]?|\d\s*[.):/]\s*[-–]?|\))'
                   r'\s*(?:(?:nhanh|gap|lai|bot|het|luon|em|e|minh|cai|chiec|\d+|bo|dan|gian|ca|nguyen|full|lay|tat ca|toan bo|them|cho ae|ae|cac|may|dum|mot|re|'
                   r'tron|gon|le|la|ban|bay|con|nhung|combo|cong ty|ai|co|kv \w+)\s+){0,4}$')
TANK_FOR = re.compile(r'\b(?:cho|hop|hop voi|phu hop|danh cho|trang tri|decor|deco|setup|set|set up|trong|vao|vo|len|sang|xuong|cua|tren|duoi|ra ngoai|'
                      r'chat|dong|canh|quanh|treo|nap|nap day|vat tha|chuyen|don|lat|sat khuan|lam sach|don ve sinh|ve sinh|lau chui|theo|giup|bien|'
                      r'nuoc|mat|goc|day|dang|dua|ve|tha|tung|moi|khap|tha|dong|tien|doi|bi|hu|vo|k|ko|khong|xai|gan|chinh|noi|lay|het|do|san bot lay|qua|'
                      r'phong|hang|kinh|nen|ghep|cat|de|nhin|roi|1 2|cay|son|choi)\s+(?:(?:kt|kich thuoc|size|cac|nhieu|loai|mot|moi|moi loai|chiec|nhung|may|cai|1|2|dan|gian|nhau|con)\s+){0,3}$')
# The same letters with other accents: "bỏ bể", "thành bể", "cân bể 100".
NOT_TRADE = re.compile(r'(?:\b(?:bỏ|thành|cân|sét|hết cả)|\bkê (?:đc |được )?(?:bao )?(?:nhiêu )?giàn|\bđể đc nhiều giàn)\s+$')
# "bơm hồ 533", "lũa cầu vồng hồ 80": the tank only gives the size of the thing before it.
OWNER = re.compile(r'\b(?:lua|kst|bom|den|loc|layout|duong mai|dang long|mi nuong|nap|quat|tranh|cay|goc mi)\b(?!.*\b(?:va|kem|luon|full|vs|k|\d+k)\b)')
NOT_TANK = re.compile(r'\s+(?:chi minh|diep|so|kieng|nat|goc|da bay|keo|dang chay|bth|cat|chu|oranda|ranchu)\b')
ADVICE = re.compile(r'\b(?:e|em|minh)\s+(?:tinh|dinh)\s+(?:lam|dung|choi|mua)\b|\b(?:on|ok|hop|an toan) (?:khong|ko|k)\b|\bcho (?:e|em|minh) hoi\b(?!.*\b(?:ban|pass|tim|mua|thanh ly)\b)')
# Stands and racks. A bare "chân" may also hold a lamp, so it needs proof of a tank.
STAND = re.compile(r'\b(?:chan ke|chan ho|ke ho|ke be|tu ho|chan be|chan tu|ke sat|ke han|ke nho|\d+ ke)\b')
FEET = re.compile(r'\b(?:chan|ke|tu|de)\s*(?:sat|inox|go|hdf|dep|vuong|cao|dai|theo ho|luon|full|m)?\s*:?\s*(?=(\d{2,3}\s*[x×*\-/ .]\s*\d{2,3}|\d+\s*(?:tang|lan)\b|dai \d|\d{3}\b|\d\s*m\b|m\d))?')
LAMP = re.compile(r'\b(?:den|ufo|t90|led|treo|wrgb|kit)\b')


def tanks(plain, shown, whole):
    """Yield (name, evidence, weight) for tanks, stands and tubs on one line."""
    has_glass = bool(GLASS.search(whole))
    advice = bool(ADVICE.search(whole))
    word = False
    for m in WORD.finditer(plain):
        actual = tone(shown[m.start():m.end()])
        if actual not in (tone('hồ'), tone('bể'), tone('bề'), tone('hố'), tone('tank'), tone('ho')):
            continue
        before, after = plain[:m.start()], plain[m.end():]
        if NOT_TANK.match(after) or re.search(r'\b(?:tha|dong|sa|giang)\s+$', before) and m[0] == 'ho' or before.endswith('#'):
            continue
        if NOT.search(before) or NOT_TRADE.search(shown[:m.start()]):
            continue
        stand = re.search(r'\b(?:chan|ke|tu|chan ke|chan tu)\s+(?:ho\s+)?$', before)
        if stand and re.search(r'(?:chân|kệ|tủ|chan)', shown[stand.start():stand.end()]):
            word = True
            if not LAMP.search(SEP.split(before)[-1]):
                yield 'Chân hồ / tủ', (stand[0]+m[0]).strip(), STRONG
            continue
        if FOR.search(before) or TANK_FOR.search(before) or ON.search(before) or OWNER.search(SEP.split(before)[-1]):
            continue
        sized, kind, usual = SIZED.match(after), KIND.match(after), PLAIN.match(after)
        trade = TRADE.search(before)
        weight = (STRONG if sized or trade and (kind or usual or trade[0].strip(' -+–•●').strip()) or kind else DROP)
        # "Bể cá đĩa" shows discus; "pass bể cá đĩa" sells the tank.
        if not sized and re.match(r'\s+ca\s+(?:dia|rong|koi|vang|betta|la han|chep|chuot)\b', after) and not (trade and re.search('[a-z]', trade[0])):
            continue
        if weight and (advice or GIFT.search(before)):
            weight = WEAK
        if weight:
            word = True
            tail = sized or kind or usual
            yield 'Hồ kính', (m[0]+(tail[0] if tail else '')).strip(), weight
    cube = re.search(r'(?<!\w)(?:cu\s?bic|cupic|cub|cu|cnm)\s*(?:4 lop\w*\s*)?(?=\d{2}\b|\d\s*m|mini|4 lop|new|\d+\s*lop)', plain)
    if cube and tone(shown[cube.start():cube.end()].split()[0])[1] == [''] and not FOR.search(plain[:cube.start()]):
        yield 'Hồ kính', cube[0].strip(), WEAK if advice else STRONG
    preset = SET.search(plain)
    if preset and not word:
        yield 'Hồ kính', preset[0], WEAK if advice else STRONG
    lamp = LAMP.search(plain)
    for m in STAND.finditer(plain):
        if m[0].endswith((' ho', ' be')):
            continue
        yield 'Chân hồ / tủ', m[0], STRONG
    for m in FEET.finditer(plain):
        segment = SEP.split(plain[:m.start()])[-1]
        if not re.match(r'chan|kệ|ke|tu|de', m[0]) or tone(shown[m.start():m.start()+len(m[0].split()[0])]) not in map(tone, ('chân', 'kệ', 'tủ', 'chan')):
            continue
        material = re.search(r'\b(?:sat|inox|go|hdf)\b', m[0])
        if m[1] and not LAMP.search(segment) or material and not lamp and (word or has_glass or BARE.search(whole)):
            yield 'Chân hồ / tủ', plain[m.start():m.end()+(len(m[1]) if m[1] else 0)].strip(), STRONG
    # Naked numbers are a tank only next to glass: the same "cao 50 ngang 40" also describes driftwood.
    head = re.search(r'\b(?:loc|den|chan|ke|khay|lua|go|da|may|thung|hop|box|nap|layout|xop|tranh|canh|tau)\b', plain)
    if has_glass and not word:
        dims = BARE.search(plain) or (SIDES.search(plain) if len(SIDES.findall(plain)) > 1 else None)
        if dims and not (head and head.start() < dims.start()) and not NOT.search(plain[:dims.start()]):
            yield 'Hồ kính', dims[0].strip(), WEAK if advice else STRONG
