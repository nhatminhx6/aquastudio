"""Local aquarium market classification. Never alters source snapshots."""
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from collections import defaultdict
from contextlib import closing
from difflib import SequenceMatcher
from ..prices import fold, PRICE, TANK_DIMENSIONS

TAXONOMY_PATH = Path(__file__).with_name('taxonomy.json')
TAXONOMY = json.loads(TAXONOMY_PATH.read_text())
CATEGORIES = {k: v['label'] for k, v in TAXONOMY.items()} | {'other': 'Khác', 'unknown': 'Chưa xác định'}
INTENTS = {'sell':'Chào bán','buy':'Tìm mua','exchange':'Trao đổi','clearance':'Thanh lý',
           'ask':'Hỏi giá','share':'Chia sẻ','unknown':'Chưa xác định'}
VERSION = '1.3-' + hashlib.sha256(TAXONOMY_PATH.read_bytes()).hexdigest()[:12]
try:
    from rapidfuzz import process, fuzz
except ImportError:
    process = fuzz = None
PATTERNS = [(cat, name, re.compile(r'(?<!\w)(?:'+'|'.join(re.escape(fold(a)) for a in sorted(aliases,key=len,reverse=True))+r')(?!\w)'))
            for cat, group in TAXONOMY.items() for name, aliases in group['entities'].items()]
# Strict single-token fuzzy matching, never fuzzy-match generic words.
FUZZY = {fold(a):(cat,name) for cat,g in TAXONOMY.items() for name,aliases in g['entities'].items()
         for a in aliases if a.isascii() and a.isalpha() and len(a)>=6}
RULES = {
 'exchange':r'\b(?:can doi|muon doi|giao luu|doi .{1,45} sang|gl ae|trao doi)\b',
 'clearance':r'\b(?:thanh ly|tli|can bay|xa dan|xa hang|dung cuoc choi|don ho|ly thanh)\b',
 'buy':r'\b(?:can mua|tim mua|muon mua|can tim|dang tim|ai ban|ai co|muon lay|xin mua)\b',
 'ask':r'\b(?:xin gia|hoi gia|gia bao nhieu|bao nhieu tien|gia sao|gia bn)\b',
 'sell':r'\b(?:can ban|ban luon|ban si|ban le|chao ban|pass|co san|san hang|moi ve|hang moi|moi khai thac|moi ca nha|moi ae|moi ace|bao ship|ship toan quoc|shipp? code|kem gia|co gia|lh e|lien he|ib em|chuyen cung cap|gia\s*\d)\b',
 'share':r'\b(?:chia se|kinh nghiem|huong dan|hoi cach|hoi dap|hom nay|xin tu van)\b',
}
def normalized(text):
    import unicodedata
    return fold(''.join(c for c in unicodedata.normalize('NFKC', text or '') if unicodedata.category(c)!='Cf')).lower()

def contextual_match(cat, name, match, line, original):
    """Check the local phrase before turning a dictionary hit into a product."""
    token = match[0]
    before, after = line[:match.start()], line[match.end():]
    if cat == 'fish':
        if token == 'tu van' and re.search(r'\btư vấn\b', original) and not re.search(r'\btứ vân\b', original):
            return False
        if token == 'tu van' and re.search(r'\b(?:can|xin|nho|duoc|ho tro)\s*$', before):
            return False
        if token in ('cau vong','neon','but chi','tam giac','phuong hoang','canh buom'):
            if re.search(r'\b(?:lua|go|den|thanh led|mau|hinh|dang|kieu|layout|khoi|da|cay)\b[^,;:+]{0,60}$',before):
                if not re.search(r'\b(?:ca|dan|con|cap|be ca canh)\s*$',before):
                    return False
            if re.match(r'\s+(?:led|light|trang tri|hop be|gan ho)\b', after):
                return False
        if re.search(r'\b(?:thuc an|cam|thuoc|loc|den|ho|be)\s+(?:danh )?cho\s+(?:ca\s+)?$',before):
            return False
    if cat == 'materials' and token == 'lua':
        if re.search(r'\blúa\b',original) and not re.search(r'\blũa\b',original):
            return False
        if re.match(r'\s+mem\b',after) or re.search(r'\d+\s*$',before):
            return False
    if cat == 'equipment' and token == 'den' and re.search(r'\b(?:đến|đen)\b',original) and not re.search(r'\bđèn\b',original):
        return False
    if cat == 'tanks' and name == 'Hồ kính':
        if re.search(r'\b(?:giup|trong|hop voi|cho|phan nen|trang tri|lam sach|voi|bo vao|danh cho)\s+(?:nhieu |cac |mot )?$',before):
            return False
        if token in ('be ca','ho ca') and re.match(r'\s+(?:gi|dia|vang|rong|canh|betta|koi|neon)\b',after):
            return False
    return True


def classify(row):
    raw = row.get('text') or ''
    text = normalized(raw)
    entities = []
    def add(cat, name, evidence, method='rule'):
        if not any(e['category']==cat and e['name']==name for e in entities):
            entities.append(dict(category=cat,name=name,evidence=evidence,method=method))
    import unicodedata
    for original in unicodedata.normalize('NFKC',raw).lower().splitlines():
        line=normalized(original)
        # Generic references to a tank in a fish/plant offer are not a tank offer.
        for cat,name,pattern in PATTERNS:
            match=next((m for m in pattern.finditer(line)
                        if contextual_match(cat,name,m,line,original)),None)
            if not match:
                continue
            if cat=='tanks' and name=='Hồ kính' and re.search(r'\b(?:cho|trong|bo|hop|vao|ve|lam|sach|bo sung|phu hop voi)\s+(?:cai\s+)?(?:ho|be)\b',line) and not re.search(r'\b(?:ban|pass|thanh ly|gia cong)\s+(?:ho|be)\b',line):
                continue
            if cat=='materials' and name=='Lũa' and match[0]=='lua' and re.search(r'\d+\s+lua\b',line):
                continue
            if cat=='plants' and name=='Rêu' and re.search(r'\b(?:chui|an|diet|sach|xu ly)\s+reu\b',line):
                continue
            add(cat,name,match[0])
        if re.search(r'(?<!\w)l\d{3}(?!\w)',line): add('fish','Pleco','mã L-number')
        if re.search(r'\b(?:ho|be|tank)\s*\d{1,3}(?:\s*[x×*\-]\s*\d{1,3}){2}\b',line) and not re.search(r'\b(?:cho|hop|trong)\s+(?:ho|be)\b',line):
            add('tanks','Hồ kính','kích thước hồ')
        if TANK_DIMENSIONS.search(line): add('tanks','Hồ kính','kích thước cao/ngang/sâu')
        if not any(e['category']=='fish' for e in entities) and re.search(r'\b(?:ban|can mua|tim mua|pass|dan|size)\s+(?:\d+\s+con\s+)?ca\b',line):
            add('fish','Cá chưa rõ dòng','từ ngữ giao dịch cá')
    if not entities:
        for word in set(re.findall(r'\b[a-z]{6,24}\b',text)):
            if process:
                match=process.extractOne(word,FUZZY.keys(),scorer=fuzz.ratio,score_cutoff=92)
                choice=match[0] if match else None
            else:
                ranked=sorted((SequenceMatcher(None,word,a).ratio(),a) for a in FUZZY if abs(len(word)-len(a))<=1)
                choice=ranked[-1][1] if ranked and ranked[-1][0]>=.92 and (len(ranked)==1 or ranked[-1][0]>ranked[-2][0]) else None
            if choice:
                cat,name=FUZZY[choice]
                add(cat,name,word,'fuzzy')
    if not entities and re.search(r'(?<!\w)(?:cá gì|cá bị|nuôi cá|đàn cá|cá mới|cá đẹp)(?!\w)',raw,re.I):
        add('fish','Cá chưa rõ dòng','ngữ cảnh cá')
    if not entities and re.search(r'\b(?:ho|be|tank)\s*\d{2,3}(?:\s*[x×*]\s*\d{2,3}){1,2}',text):
        add('tanks','Hồ kính','kích thước hồ')
    if not entities and re.search(r'\b(?:ngam ca|tien ca|chill|tam su)\b',text):
        add('other','Thảo luận','ngữ cảnh trò chuyện')
    categories=list(dict.fromkeys(e['category'] for e in entities)) or ['unknown']
    intents=[key for key,rule in RULES.items() if re.search(rule,text)]
    if PRICE.search(raw) and not any(i in intents for i in ('buy','ask','sell','exchange','clearance')):
        intents.append('sell')
    if not intents: intents=['unknown']
    # No claim that the heuristic score is a calibrated probability.
    quality='review' if categories==['unknown'] or any(e['method']=='fuzzy' for e in entities) or all(e['name']=='Cá chưa rõ dòng' for e in entities) else 'rule'
    return dict(categories=categories, intents=intents, entities=entities,
                quality=quality, method='local', version=VERSION)

def content_key(row):
    return hashlib.sha256((row.get('text') or '').encode()).hexdigest()

def validate(result, method='manual'):
    cats=result.get('categories')
    intents=result.get('intents')
    if (not isinstance(cats,list) or not cats or len(cats)>len(CATEGORIES) or
            not all(isinstance(x,str) and x in CATEGORIES for x in cats)):
        raise ValueError('Chọn nhóm sản phẩm hợp lệ.')
    if (not isinstance(intents,list) or not intents or len(intents)>len(INTENTS) or
            not all(isinstance(x,str) and x in INTENTS for x in intents)):
        raise ValueError('Chọn mục đích hợp lệ.')
    cats=list(dict.fromkeys(cats)); intents=list(dict.fromkeys(intents))
    if len(cats)>1 and 'unknown' in cats: cats.remove('unknown')
    if len(intents)>1 and 'unknown' in intents: intents.remove('unknown')
    entities=result.get('entities',[])
    if not isinstance(entities,list) or len(entities)>50: raise ValueError('Danh sách sản phẩm không hợp lệ.')
    clean=[]
    for e in entities:
        if not isinstance(e,dict) or e.get('category') not in cats or not isinstance(e.get('name'),str) or not e['name'].strip() or len(e['name'])>120:
            raise ValueError('Tên hoặc nhóm sản phẩm không hợp lệ.')
        clean.append(dict(category=e['category'], name=e['name'].strip(), evidence=str(e.get('evidence',''))[:400], method=method))
    return dict(categories=cats,intents=intents,entities=clean,method=method,
                quality='verified' if method=='manual' else 'review',version=VERSION)

class ClassificationStore:
    def __init__(self,path):
        self.path=Path(path)
    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(self.path,timeout=10)
        db.execute('CREATE TABLE IF NOT EXISTS labels(post_id TEXT, content_hash TEXT, version TEXT, method TEXT, payload TEXT, PRIMARY KEY(post_id,content_hash))')
        db.execute('CREATE INDEX IF NOT EXISTS labels_hash_method ON labels(content_hash,method)')
        return db
    def enrich(self,rows):
        with closing(self.connect()) as db, db:
            for row in rows:
                pid=str(row.get('id') or '')
                if not pid: continue
                key=content_key(row)
                existing=db.execute('SELECT version,method,payload FROM labels WHERE post_id=? AND content_hash=?',(pid,key)).fetchone()
                if existing and existing[1] in ('manual','ai'):
                    label=json.loads(existing[2])
                else:
                    reviewed=db.execute("SELECT DISTINCT payload FROM labels WHERE content_hash=? AND method='manual' LIMIT 2",(key,)).fetchall()
                    if len(reviewed)==1:
                        label=dict(json.loads(reviewed[0][0]),method='manual_reuse',quality='review')
                    elif existing and existing[0]==VERSION and existing[1]=='local':
                        label=json.loads(existing[2])
                    else:
                        label=classify(row)
                        db.execute('INSERT INTO labels VALUES (?,?,?,?,?) ON CONFLICT(post_id,content_hash) DO UPDATE SET version=excluded.version,method=excluded.method,payload=excluded.payload WHERE labels.method NOT IN (\'manual\',\'ai\')',(pid,key,VERSION,'local',json.dumps(label,ensure_ascii=False)))
                row['classification']=label
        return rows
    def save(self,row,result,method='manual'):
        label=validate(result,method)
        with closing(self.connect()) as db, db:
            db.execute('INSERT OR REPLACE INTO labels VALUES (?,?,?,?,?)',(str(row['id']),content_key(row),VERSION,method,json.dumps(label,ensure_ascii=False)))
        return label
    def reset(self,row):
        with closing(self.connect()) as db, db:
            db.execute('DELETE FROM labels WHERE post_id=? AND content_hash=?',(str(row['id']),content_key(row)))
        return self.enrich([row])[0]['classification']

def market_categories(label):
    # Preserve all source tags, but separate mixed posts from the fish-only feed.
    cats=label.get('categories') or ['unknown']
    if 'fish' in cats and len(cats)>1:
        return ['mixed' if c=='fish' else c for c in cats]
    return cats


def offer_category(offer):
    # Prefer the seller's words over a possibly incorrect inferred name.
    cats=classify({'text':offer.get('Dòng ghi giá') or ''})['categories']
    if cats==['unknown']:
        cats=classify({'text':offer.get('Dòng') or ''})['categories']
    return 'fish' if cats==['fish'] else cats[0] if len(cats)==1 else 'unknown'
