"""Local, evidence-first demand analysis. Counts signals, never people or orders."""
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from .prices import PRICE, SIZE, UNKNOWN_FISH, fold, sign, terms, quotes

VN = timezone(timedelta(hours=7))
BUY, TAKE, STOCK, SHIP, ASK, INFO, SELL = (
    'Tìm mua','Muốn lấy','Hỏi tồn','Hỏi ship','Hỏi giá','Xin thông tin','Chào bán')
RULES = [(TAKE,r'chot|lay cho (?:minh|em)|(?:minh|em|anh|e) lay|cho (?:minh|em|anh|e) \d+'),
         (BUY,r'can mua|tim mua|muon mua|can tim|dang tim|ai (?:ban|co|pass)|xin mua|tim|can (?:\d+|vai)'),
         (STOCK,r'con (?:hang|ca|khong|ko|k|khong shop)|het chua|con .{1,18} (?:ko|khong|k)'),
         (SHIP,r'(?:co )?ship .{0,32}(?:khong|ko|k|dc|duoc)|phi ship bao nhieu'),
         (ASK,r'xin gia|cho xin gia|bao nhieu|gia (?:sao|bn|nhieu|the nao|the|voi|di)|ib gia|inbox gia|gia a'),
         (INFO,r'xin (?:info|thong tin|dia chi)')]
GEAR = re.compile(r'\b(?:thức ăn|đèn|lũa|lọc|cám|máy bơm|hồ kính|bể kính|phụ kiện|thuốc|phân nền)\b',re.I)
SALE = re.compile(r'\b(?:pass|can ban|thanh ly|xa dan|xa hang|can nhuong|moi ve|co san|ban si|can ra|can tru)\b')


def catalog(text: str):
    if not isinstance(text,str) or len(text)>400:
        raise ValueError('Danh sách tối đa 400 ký tự.')
    names={}
    for entry in terms(text):
        aliases=[x.strip() for x in entry.split('|') if x.strip()]
        for a in aliases:
            if len(a)<2 or not any(c.isalpha() for c in a):
                raise ValueError('Tên cá cần ít nhất hai ký tự và có chữ.')
            if names.setdefault(fold(a),aliases[0])!=aliases[0]:
                raise ValueError('Một tên gọi đang thuộc nhiều dòng cá.')
    return names


def candidate(text):
    # Discovery is a review queue, not a verified species list.
    if GEAR.search(text):
        return None
    m=re.search(r'\b(?:cần mua|tìm mua|cần tìm|tìm|cần bán|pass|cá)\s+(?:\d+\s+)?(?:(?:con|em|cá)\s+)*([^\d,;.!?\n]+)',text,re.I)
    if not m:
        return None
    phrase=re.split(r'\b(?:size|sz|ở|tại|giá|khu vực|về|anh|ai|cho|với|ạ|ship|để)\b',m[1],flags=re.I)[0].strip(' :-')
    if 1<=len(phrase.split())<=4 and len(phrase)>2 and not re.search(r'\b(?:hồ|bể|cây|tép|shop|chỗ|người|địa chỉ|đẹp|nuôi|bơi)\b',phrase,re.I):
        return phrase
    return None


def signals(row, names):
    pattern=re.compile(r'(?<!\w)(?:'+'|'.join(map(re.escape,sorted(names,key=len,reverse=True)))+r')(?!\w)') if names else None
    def products(text):
        return {names[m[0]] for m in pattern.finditer(fold(text))} if pattern else set()
    post=row.get('text') or ''
    parent=products(post)
    events=[]
    context_ok=len(parent)==1 and not GEAR.search(post)
    if context_ok:
        # Do not attach an unspecific reply to one fish in a mixed price list.
        context_ok=not any((PRICE.search(s) or SIZE.search(s)) and not products(s)
                           for s in post.splitlines() if s.strip())
    sources=[(None,row)]+list(enumerate(row.get('comments') or []))
    for idx,item in sources:
        text=item.get('text') or ''
        for line in text.splitlines():
            if not line.strip() or GEAR.search(line):
                continue
            normalized=fold(line)
            matched=products(line)
            generic=re.fullmatch(r'(?:shop |anh |em )?(?:xin gia|gia|gia sao|gia bao nhieu|bao nhieu|bn|ib|inbox|con hang|con|ship .{1,24}|chot|lay|cho em|xin info)(?: \d+)?(?: con| cap| em)?(?: (?:a|shop|anh|khong|ko|k|voi|di))*[ ?.!]*',normalized.strip())
            if not matched and context_ok and generic:
                matched=parent
            if not matched:
                continue
            if re.search(r'\b(?:da chot|da ban|het hang|khong mua|khong lay|huy chot|ngung ban)\b',normalized):
                continue
            kind={'buy':BUY,'sell':SELL}.get(sign(line)) or next((k for k,p in RULES if re.search(r'\b(?:'+p+r')\b',normalized)),None)
            if kind==STOCK and re.search(r'\bcon (?:ai|ban nao|anh em|ae|fan)\b',normalized):
                continue
            if not kind and idx is not None and re.fullmatch(r'(?:em |minh |anh )?lay \d+ (?:con|cap)[ .!]*',normalized):
                kind=TAKE
            if kind==STOCK and re.search(r'\bcon (?:ai|ban nao|anh em|ae|fan)\b',normalized):
                continue
            if not kind and idx is not None and re.fullmatch(r'\s*(gia|bn|ib|inbox)[ ?.]*',normalized):
                kind=ASK if 'gia' in normalized or 'bn' in normalized else INFO
            if not kind and ('?' not in line and (SALE.search(normalized) or
                    (PRICE.search(line) and not re.search(r'\b(ship|cuoc|phi)\b',normalized)))):
                kind=SELL
            if not kind:
                continue
            size=SIZE.search(line)
            qty=re.search(r'\b(\d+)\s*(?:con|em|cặp|đôi)\b',line,re.I)
            prices=list(PRICE.finditer(line))
            clear=(len(matched)==1 and len(SIZE.findall(line))<=1
                   and not re.search(r'\d+\s*[-–]\s*\d+\s*[-–]\s*\d+',line)
                   and not re.search(r'\b(?:voi|va)\s+\d+\s+[a-z]',normalized))
            for name in sorted(matched):
                events.append(dict(name=name,kind=kind,text=line.strip(),comment=idx is not None,
                    cid=item.get('id'),date=item.get('published_at'),precision=item.get('published_precision'),
                    size=size[1] if clear and size else None,qty=qty[0] if clear and qty else None,
                    price=prices[0][0] if clear and len(prices)==1 and not re.search(r'\b(ship|cuoc|phi)\b',normalized) and kind in (SELL,BUY) else None))
    return events


def prepare(row, keywords, discover):
    names=catalog(keywords)
    guess=candidate(row.get('text') or '') if discover else None
    if not names and not discover:
        # Infer tentative labels from each post/comment, never from a fixed fish list.
        labels = [o['Dòng'] for o in quotes(row, '', True)]
        texts = [row.get('text')] + [c.get('text') for c in row.get('comments') or []]
        labels.extend(candidate(line) for text in texts for line in (text or '').splitlines())
        names = {fold(label): label for label in labels
                 if label and label != UNKNOWN_FISH and len(label) >= 2}
    events=signals(row,names) if names and not discover else []
    if not events and not guess:
        return False
    row['signals']=events
    row['candidate']=guess
    row['product']=', '.join(sorted({e['name'] for e in events})) or guess
    kinds={e['kind'] for e in events if not e['comment']}
    if BUY in kinds:
        row['intent']=BUY
    elif SELL in kinds:
        row['intent']='Có dấu hiệu chào hàng'
        row['offers']=quotes(row,','.join(names) if keywords else '',False)
        row['evidence']=[o['Dòng ghi giá'] for o in row['offers']]
    return True


def day(value):
    try:
        date=datetime.fromisoformat(value)
        return date.astimezone(VN).date() if date.tzinfo else None
    except (ValueError,TypeError):
        return None


def known_names(rows):
    """Prefer names from saved surveys and price evidence over free text."""
    labels=set()
    for row in rows:
        labels.update(e['name'] for e in row.get('signals',[]))
        labels.update(o['Dòng'] for o in row.get('offers',[]) if o.get('Dòng'))
    names={}
    for label in sorted(labels,key=lambda x:(len(x),x)):
        key=fold(label.strip())
        if key == fold(UNKNOWN_FISH) or key.startswith('theo ngu canh ') or len(key)<2 or GEAR.search(label):
            continue
        if not any(key.startswith(n+' ') for n in names):
            names[key]=label
    return names


def report(rows, keywords, days, today=None):
    names=catalog(keywords)
    if not names:
        names=known_names(rows)
    if days not in (0,7,30,90):
        raise ValueError('Khoảng thời gian không hợp lệ.')
    today=today or datetime.now(VN).date()
    seen=set()
    unique=set()
    missing=0
    groups=defaultdict(list)
    previous=Counter()
    prior_sample=False
    current_sample=False
    ideas={}
    dated_posts=set()
    for row in rows:
        pid=str(row['id'])
        unique.add(pid)
        dated=day(row.get('published_at'))
        if dated:
            dated_posts.add(pid)
        if days and dated:
            age=(today-dated).days
            prior_sample |= days<=age<days*2
            current_sample |= 0<=age<days
        text=row.get('text') or ''
        guess=candidate(text)
        if (guess and fold(guess) not in names and SIZE.search(text)
                and not any(re.search(r'(?<!\w)'+re.escape(n)+r'(?!\w)',fold(guess)) for n in names)
                and re.search(r'\b(?:tìm|cần mua|pass|cần bán)\b',text,re.I)):
            ideas.setdefault(fold(guess),dict(name=guess,url=row['url'],text=text[:180]))
        for event in signals(row,names) if names else row.get('signals',[]):
            name=event['name']
            comment=event['comment']
            content=' '.join(fold(text).split())
            key=(name,'demand' if event['kind'] in (BUY,TAKE) else event['kind'],(event['cid'] or (pid,event['text'])) if comment else
                 (content if len(content)>=45 else pid),comment)
            if key in seen:
                continue
            seen.add(key)
            stamp=day(event['date'])
            if not stamp:
                missing+=1
            if days:
                if not stamp:
                    continue
                age=(today-stamp).days
                if days<=age<2*days and event['kind'] in (BUY,TAKE):
                    previous[name]+=1
                if not 0<=age<days:
                    continue
            groups[name].append(dict(event,url=row['url'],pid=pid,published_at=event['date'],
                published_precision=event.get('precision'),seen_at=row.get('seen_at') or row.get('collected_at'),
                seen_precision=row.get('seen_precision')))
    result=[]
    for name in sorted(set(groups)|set(previous)|set(names.values())):
        events=groups[name]
        buy=sum(e['kind']==BUY and not e['comment'] for e in events)
        intent=sum(e['kind'] in (BUY,TAKE) for e in events)-buy
        supply=len({e['pid'] for e in events if e['kind']==SELL and not e['comment']})
        result.append(dict(name=name,buy=buy,intent=intent,supply=supply,
            asks=sum(e['kind']==ASK for e in events),
            other=sum(e['kind'] in (SHIP,STOCK,INFO) for e in events),
            previous=previous[name] if prior_sample and current_sample else None,events=events))
    result.sort(key=lambda r:-(r['buy']+r['intent']))
    return dict(dated=len(dated_posts),current=current_sample,prior=prior_sample,rows=result,posts=len(unique),missing=missing,ideas=list(ideas.values())[:40])
