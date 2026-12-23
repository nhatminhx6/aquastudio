"""Conservative line-level quotes. Preserve the seller's units."""
import re
import unicodedata


def fold(text: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower().replace('đ','d'))
                   if not unicodedata.combining(c))


# Fish groups write "cần +" for buying and "cần -" for selling, since Facebook hides sales words.
# After "em" or "mình" alone the sign needs an amount, or it is only a dash.
SIGN = re.compile(r'(?<!\bai )(?<!\bnao )\b(?:can\s*\(?\s*([-+–—−➖➕])(?!\s*[/+-]|\s*(?:mua|tim|ban)\b)'
                  r'|(?:e|em|minh)\s*\(?\s*([-+–—−➖➕])(?=\s*\)?\s*(?:$|\d|(?:cap|bay|dan|con|bot|nguyen)\b)))')


def sign(line: str) -> str | None:
    found = SIGN.search(fold(line))
    return found and ('buy' if (found[1] or found[2]) in '+➕' else 'sell')


def terms(text: str) -> list[str]:
    return list(dict.fromkeys(t.strip() for t in re.split('[,;\\n]', text) if t.strip()))


PRICE = re.compile(r'(?<![\w.,])(?:\d+(?:[.,]\d+)?\s*(?:k|nghìn|ngàn|tr|triệu|củ)|\d{1,3}(?:[.,]\d{3})+\s*(?:đ|₫|vnd|đồng)?|\d{4,}\s*(?:đ|₫|vnd|đồng))(?!\w)(?:\s*/\s*(?:con|cặp|đôi|lô|đàn|e|bầy)\b)?',re.I)
SIZE = re.compile(r'\b(?:size|sz|s)\s*[:=]?\s*(\d{1,2}(?:[.,]\d)?(?:\s*[-–~]\s*\d{1,2}(?:[.,]\d)?)?(?:\s*(?:cm|mm))?)(?![\w.,]?\d|\w)',re.I)
OTHER = re.compile(r'\b(?:thuc an|cam ca|den led|may loc|may suoi|ho ca|be ca|bo loc|phan nen|lua trang tri|phu kien|may bom|may sui|loc ngoai|ho kinh|be kinh|thuoc|chan ho|tim mua|can mua|xin gia|hoi gia|gia bao nhieu|can tim|mua lai)\b')
COST = re.compile(r'(?:phi ship|ship|cuoc|van chuyen|coc|giam|den led|may loc|be|ho|loc)\s*[:=+]?\s*$')
TANK_DIMENSIONS = re.compile(r'\b(?:cao|dai|ngang|ngan|rong|sau)\s*\d+(?:[.,]\d+)?(?:\s*cm)?\s*[,x×/-]?\s*(?:cao|dai|ngang|ngan|rong|sau)\s*\d+', re.I)
UNKNOWN_FISH = 'Chưa nhận diện'


def inferred_name(prefix: str) -> str:
    """Tentative label from the text immediately before an explicit price."""
    prefix = re.sub(r'^[\s•*+\-–]+', '', prefix)
    prefix = re.sub(r'^(?:(?:cần bán|bán|pass|xả đàn|thanh lý|cá|new|sale)\s+)+', '', prefix, flags=re.I)
    prefix = re.sub(r'^\d+\s*(?:con|em|cặp|đôi)\s+', '', prefix, flags=re.I)
    prefix = re.split(r'\b(?:size|sz|giá|price|chỉ|đồng giá)\b|(?<!\w)\d+(?=\s|cm\b|mm\b|$)', prefix, maxsplit=1, flags=re.I)[0].strip(' :;,.=-–')
    plain = fold(prefix)
    if (not 1 <= len(prefix.split()) <= 6 or len(prefix) < 2
            or not re.fullmatch(r"[\w\s'().-]+", prefix)
            or plain in {'ca', 'ca moi', 'moi ve', 'hang moi', 'hang', 'gia', 'gia ban', 'dong', 'con', 'cap', 'dan'}
            or re.search(r'\b(?:ship|combo|gia|inbox|lien he|thanh ly|dong gia|toan bo|ca dep|anh em|hom nay)\b', plain)):
        return UNKNOWN_FISH
    return prefix


def written(text: str) -> list[str]:
    """Every price written in a post, whatever it sells. Shipping and deposits are left out."""
    found = []
    for line in (text or '').splitlines():
        found += [m.group().strip() for m in PRICE.finditer(line) if not re.search(
            r'(?:phi ship|ship|cuoc|van chuyen|coc|giam)\s*[:=+]?\s*$', fold(line[:m.start()]))]
    return list(dict.fromkeys(found))


def quotes(row: dict, keywords: str, comments: bool) -> list[dict]:
    names=sorted(terms(keywords),key=len,reverse=True)
    pattern=re.compile(r'(?<!\w)(?:'+ '|'.join(re.escape(fold(t)) for t in names)+r')(?!\w)') if names else None
    sources=[('Bài', row.get('text'))]
    if comments:
        sources.extend(('Bình luận',c.get('text')) for c in row.get('comments') or [])
    results=[]
    for source,text in sources:
        lines=[s.strip() for s in (text or '').splitlines() if s.strip()]
        for i,line in enumerate(lines):
            label=line
            if i and re.match(r'^(?:giá(?: bán| lẻ| sỉ)?|price)\s*[:=]?\s*\d',line,re.I):
                label=lines[i-1]+' '+line
            plain=fold(label)
            hits=list(pattern.finditer(plain)) if pattern else []
            if (pattern and not hits) or OTHER.search(plain) or TANK_DIMENSIONS.search(plain) or re.search(r'\b(?:đèn|hồ|bể|lọc|máy|cám)\b',label,re.I) or '?' in label:
                continue
            prices=[m for m in PRICE.finditer(line) if not COST.search(fold(line[:m.start()]))]
            if len(prices)!=1 or (pattern and len({h.group() for h in hits})!=1):
                continue
            price=prices[0]
            before=fold(label[:len(label)-len(line)+price.start()])
            if re.search(r'(?:\d\s*[-–~]|\b(?:size|sz))\s*$',before):
                continue
            size=SIZE.search(label)
            name=(next(t for t in names if fold(t)==hits[0].group()) if pattern
                  else inferred_name(label[:len(label)-len(line)+price.start()]))
            results.append({'Dòng':name,'Size':size[1] if size else '—',
                            'Giá gốc':price.group().strip(),'Nguồn':source,
                            'Ghi chú':'Tự lọc · cần kiểm tra' if pattern else 'Tự lọc · tên và giá cần kiểm tra',
                            'Dòng ghi giá':label})
    return results
