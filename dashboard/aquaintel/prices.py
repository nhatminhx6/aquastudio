"""Conservative line-level quotes. Preserve the seller's units."""
import re
import unicodedata


def fold(text: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower().replace('đ','d'))
                   if not unicodedata.combining(c))


def terms(text: str) -> list[str]:
    return list(dict.fromkeys(t.strip() for t in re.split('[,;\\n]', text) if t.strip()))


PRICE = re.compile(r'(?<![\w.,])(?:\d+(?:[.,]\d+)?\s*(?:k|nghìn|ngàn|tr|triệu|củ)|\d{1,3}(?:[.,]\d{3})+\s*(?:đ|₫|vnd|đồng)?|\d{4,}\s*(?:đ|₫|vnd|đồng))(?!\w)(?:\s*/\s*(?:con|cặp|đôi|lô|đàn|e|bầy)\b)?',re.I)
SIZE = re.compile(r'\b(?:size|sz|s)\s*[:=]?\s*(\d{1,2}(?:[.,]\d)?(?:\s*[-–~]\s*\d{1,2}(?:[.,]\d)?)?(?:\s*(?:cm|mm))?)(?![\w.,]?\d|\w)',re.I)
OTHER = re.compile(r'\b(?:thuc an|cam ca|den led|may loc|may suoi|ho ca|be ca|bo loc|phan nen|lua trang tri|phu kien|may bom|may sui|loc ngoai|ho kinh|be kinh|thuoc|chan ho|tim mua|can mua|xin gia|hoi gia|gia bao nhieu|can tim|mua lai)\b')
COST = re.compile(r'(?:phi ship|ship|cuoc|van chuyen|coc|giam|den led|may loc|be|ho|loc)\s*[:=+]?\s*$')


def quotes(row: dict, keywords: str, comments: bool) -> list[dict]:
    names=sorted(terms(keywords),key=len,reverse=True)
    if not names:
        return []
    pattern=re.compile(r'(?<!\w)(?:'+ '|'.join(re.escape(fold(t)) for t in names)+r')(?!\w)')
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
            hits=list(pattern.finditer(plain))
            if not hits or OTHER.search(plain) or re.search(r'\b(?:đèn|hồ|bể|lọc|máy|cám)\b',label,re.I) or '?' in label:
                continue
            prices=[m for m in PRICE.finditer(line) if not COST.search(fold(line[:m.start()]))]
            if len(prices)!=1 or len({h.group() for h in hits})!=1:
                continue
            price=prices[0]
            before=fold(label[:len(label)-len(line)+price.start()])
            if re.search(r'(?:\d\s*[-–~]|\b(?:size|sz))\s*$',before):
                continue
            size=SIZE.search(label)
            name=next(t for t in names if fold(t)==hits[0].group())
            results.append({'Dòng':name,'Size':size[1] if size else '—',
                            'Giá gốc':price.group().strip(),'Nguồn':source,
                            'Ghi chú':'Tự lọc · cần kiểm tra','Dòng ghi giá':label})
    return results
