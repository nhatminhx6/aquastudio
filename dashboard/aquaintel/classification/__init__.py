"""Local aquarium market classification. Never alters source snapshots."""
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from collections import defaultdict
from contextlib import closing
from difflib import SequenceMatcher
from ..prices import fold
from .context import STRONG, aligned, spelled, tanks, weigh
from . import purpose

TAXONOMY_PATH = Path(__file__).with_name('taxonomy.json')
TAXONOMY = json.loads(TAXONOMY_PATH.read_text())
CATEGORIES = {k: v['label'] for k, v in TAXONOMY.items()} | {'other': 'Khác', 'unknown': 'Chưa xác định'}
INTENTS = {'sell':'Chào bán','buy':'Tìm mua','exchange':'Trao đổi','clearance':'Thanh lý',
           'ask':'Hỏi đáp','share':'Chuyện trò','unknown':'Chưa rõ'}
# One group per post, read from its purposes.
KINDS = {'offer': ('sell', 'clearance', 'exchange'), 'want': ('buy',), 'question': ('ask',), 'talk': ('share',)}
# Any change to the rules or the dictionary relabels saved posts. Manual and AI labels stay.
VERSION = '2.0-' + hashlib.sha256(b''.join(p.read_bytes() for p in (TAXONOMY_PATH, Path(__file__), Path(__file__).with_name('context.py'), Path(purpose.__file__), purpose.MODEL_PATH,
                                                                 *(Path(__file__).parent.with_name(name) for name in ('listener.py', 'leads.py', 'prices.py'))))).hexdigest()[:12]
try:
    from rapidfuzz import process, fuzz
except ImportError:
    process = fuzz = None
PATTERNS = [(cat, name, re.compile(r'(?:(?<!\w)|(?<![^\W\d_])(?!\d))(?:'+'|'.join(re.escape(fold(a)) for a in sorted(aliases,key=len,reverse=True))+r')(?!\w)'))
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
# Words that only fish sellers and keepers use. They prove a fish post, not which fish.
FISH_TALK = re.compile(r'\b(?:ca boi|len ky|nhu ky|nhu ki|full trong|full ky|full ki|longfin|uom mam|de trung|ca san moi|ca bot|bay ca|dan ca|'
                       r'sz\s*\d+|vay vi|theo moi|thuan cam|an cam|body|lech size|xuat chuong|bung bau|bau bi|(?:tru|co|xa|xa bot) (?:nhiu day|nhieu) ca|it ca(?! nhan))\b')


def goods(raw):
    """Every product on every line with its weight, strongest hit first per product."""
    lines = [aligned(line) for line in (raw or '').splitlines() if line.strip()]
    whole = '\n'.join(plain for _, plain in lines)
    found = {}
    def add(cat, name, evidence, weight, method='rule'):
        if weight and weight > found.get((cat, name), (0,))[0]:
            found[cat, name] = weight, evidence, method
    for shown, plain in lines:
        hits = [(cat, name, m) for cat, name, pattern in PATTERNS if cat != 'tanks' or name == 'Chậu nuôi cá'
                for m in pattern.finditer(plain)]
        for cat, name, m in hits:
            # "vật liệu lọc" is not a filter and "rong la hán" is not a fish: the longer name wins.
            if any(o.start() <= m.start() and m.end() <= o.end() and len(o[0]) > len(m[0])
                   and spelled(o[0], shown[o.start():o.end()], plain[o.end():]) for _, _, o in hits):
                continue
            add(cat, name, m[0], weigh(cat, name, m[0], m, plain, shown))
        for name, evidence, weight in tanks(plain, shown, whole):
            add('tanks', name, evidence, weight)
        for code, name in (('l', 'Pleco'), ('cw', 'Cá chuột')):
            if re.search(rf'(?<!\w){code}\d{{3}}(?!\w)(?!\s*/\s*h)', plain):
                add('fish', name, f'mã {code.upper()}-number', STRONG)
    return found, whole


def kind_of(intents):
    """The group a post belongs to. A label set by hand may hold several purposes; the request wins."""
    return next((kind for kind in ('want', 'offer', 'question', 'talk') if set(KINDS[kind]) & set(intents)), 'unsure')


def intents_of(kind, hints):
    """Purposes that agree with the group. The keyword rules only tell the kinds of offer apart."""
    if kind == 'offer':
        return [i for i in hints if i in KINDS['offer']] or ['sell']
    if kind == 'want':
        return ['buy'] + [i for i in hints if i == 'exchange']
    return list(KINDS.get(kind, ('unknown',)))


def classify(row):
    raw = row.get('text') or ''
    found, text = goods(raw)
    strong = {k: v for k, v in found.items() if v[0] == STRONG}
    if not any(cat == 'fish' for cat, _ in found):
        talk = re.search(r'\b(?:ban|can mua|tim mua|tim|pass|dan|size|thanh ly|bay)\s+(?:(?:\d+|con|het|bot)\s+)*ca\b(?!\s*(?:bo|nhan|hai|2|cum|combo|chau)\b)', text)
        # Generic fish words are weaker than any product the post names.
        if talk and not strong or FISH_TALK.search(text) and not strong:
            found['fish', 'Cá chưa rõ dòng'] = STRONG, 'từ ngữ giao dịch cá', 'rule'
            strong = {k: v for k, v in found.items() if v[0] == STRONG}
    chosen = strong or found
    # Tanks, algae and food that are only mentioned say nothing about the goods.
    entities = [dict(category=cat, name=name, evidence=evidence, method=method)
                for (cat, name), (_, evidence, method) in chosen.items()]
    if not entities:
        for word in dict.fromkeys(re.findall(r'\b[a-z]{6,24}\b', text)):
            if process:
                match = process.extractOne(word, FUZZY.keys(), scorer=fuzz.ratio, score_cutoff=92)
                choice = match[0] if match else None
            else:
                ranked = sorted((SequenceMatcher(None, word, a).ratio(), a) for a in FUZZY if abs(len(word)-len(a)) <= 1)
                choice = ranked[-1][1] if ranked and ranked[-1][0] >= .92 and (len(ranked) == 1 or ranked[-1][0] > ranked[-2][0]) else None
            if choice and not any(e['name'] == FUZZY[choice][1] for e in entities):
                cat, name = FUZZY[choice]
                entities.append(dict(category=cat, name=name, evidence=word, method='fuzzy'))
    if not entities and re.search(r'(?<!\w)(?:cá gì|cá bị|nuôi cá|đàn cá|cá mới|cá đẹp|cặp cá|con cá|kè)(?!\w)', raw, re.I):
        entities.append(dict(category='fish', name='Cá chưa rõ dòng', evidence='ngữ cảnh cá', method='rule'))
    if not entities and re.search(r'\b(?:nhan (?:van )?chuyen ho|don ve sinh|thi cong|sua chua ho)\b', text):
        entities.append(dict(category='other', name='Dịch vụ', evidence='ngữ cảnh dịch vụ', method='rule'))
    if not entities and re.search(r'\b(?:ngam ca|tien ca|chill|tam su)\b', text):
        entities.append(dict(category='other', name='Thảo luận', evidence='ngữ cảnh trò chuyện', method='rule'))
    categories = list(dict.fromkeys(e['category'] for e in entities)) or ['unknown']
    intents = [key for key, rule in RULES.items() if re.search(rule, text)]
    intents = intents_of(purpose.kind(row), intents)
    # No claim that the heuristic score is a calibrated probability.
    quality = ('review' if categories == ['unknown'] or not strong or any(e['method'] == 'fuzzy' for e in entities)
               or all(e['name'] == 'Cá chưa rõ dòng' for e in entities) else 'rule')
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
                if row.get('raw_text') and not (existing and existing[1] in ('manual','ai')):
                    # A label set by hand before the text was cleaned still belongs to this post.
                    earlier=db.execute("SELECT version,method,payload FROM labels WHERE post_id=? AND content_hash=? AND method IN ('manual','ai')",(pid,content_key(dict(text=row['raw_text'])))).fetchone()
                    existing=earlier or existing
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
