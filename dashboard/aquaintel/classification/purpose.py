"""What a post is for: an offer, a buyer's request, a question or just talk.

A small linear model learned from hand-labelled posts of the owner's groups. Training needs
scikit-learn (see train.py); reading the learned weights here needs only the standard library.
"""
import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from ..prices import PRICE, SIZE, fold, sign

SURE = .65     # Below this the post goes to 'unsure' instead of a guess.
WORDS, FLAGS = 1, .15     # How much the wording and the yes/no signs weigh against each other.
LABELS = {'offer': 'Tin rao', 'want': 'Cần mua', 'question': 'Hỏi đáp', 'talk': 'Chuyện trò', 'unsure': 'Chưa rõ'}
MODEL_PATH = Path(__file__).with_name('purpose.json')
NOISE = re.compile(r'[\u200b-\u200f\u2060\ufeff\u00ad]|ẩn bớt|xem thêm')
PHONE = re.compile(r'(?<!\d)(?:\+?84|0)(?:[\s.\-]?\d){8,10}(?!\d)')
# Sellers write prices in ways that Facebook does not catch: 1tr2, 400 lúa, 5 xị, 6.o0, 3.0.0, 1₫5.
MONEY = re.compile(r'(?<!\w)(?:\d+(?:[.,]\d+)?\s*(?:k|ka|ca|canh|cu|lua|xi|xu|bao|tr|trieu|m)\d{0,3}(?!\w)|\d+\s*[₫đ@]\s*\d*|\d(?:[.,][\do]){2,}\b|\d+x{2,}|\d+\s*/\s*\d*\s*(?:c|con|cap|be|1)\b)')
DIMS = re.compile(r'(?<!\d)(?:\d{2,3}\s*[x×*.,/\- ]\s*){1,2}\d{2,3}(?!\d)|(?<!\w)\d?m\d{0,2}\s*[x×*/\- ]\s*\d{2}|(?<!\w)[3-9]{3}(?!\w)|\b(?:dai|ngang|rong|cao|sau)\s*\d')
COUNT = re.compile(r'(?<!\w)\d+\s*(?:con|em|be|cap|c|cay|bo|cai|tui|chau|bui|ngon|cuc|bich|lon)\b')
NO = r'(?:khong|khongg?|khog|khum|hong|hok|hk|kh|ko|k|o)'
PEOPLE = r'(?:cac|may|moi|nguoi|mn|mng|ae|ace|anh|em|chi|ban|bac|ni|cao|nhan|thay|sep|shop|e|a|nha|nhe|nhi|ta|vay|v|the|day|ha|ah|dc|duoc)'
ASKING = re.compile(rf'\?|\b{NO}(?: {PEOPLE}){{0,5}}\s*(?:$|[.,!;…])|\b(?:bi gi|bi sao|tai sao|vi sao|sao vay|lam sao|lam ntn|ntn|the nao|nhu nao|bao lau|(?:ca|oc|con|dong|ma|benh|cay) gi|'
                    r'gi (?:v|vay|a|day|the)|bao nhieu (?:la )?hop ly|cho (?:em|e|minh) (?:hoi|xin)|xin (?:y kien|kinh nghiem|cach|tip)|y kien|chi (?:giup|giao|em|minh|voi)|co nen|co cach nao)\b')
# Someone asking who has, sells or lets go of a thing is a buyer, even with a seller's word in the sentence.
SEEKING = re.compile(rf'\b(?:ai|nao)(?: \w+){{0,6}}? (?:co|ban|du|tly|tli|tl|ly|thanh|pass|pas|passs|chia|nhuong|xa|bay|tang)\b(?: [^\W_]+){{0,14}}? {NO}(?: {PEOPLE}){{0,4}}\s*(?:$|[.,!?])|'
                     r'\bqu?(?:ang|an) (?:vo|vao|em|minh)\b|\b(?:e|em|minh) (?:lum|lay|bat) tan (?:noi|nha)\b|^\+|(?<!\bai )(?<!\bnao )(?<!\bae )(?<!\bace )\b(?:can|tim|muon|dang|hoi|thu) mua\b|\b(?:tim|kiem) (?!hieu|chu|nha moi|nguoi (?:mua|lay|nhan|nuoi))\w+')
GIVING = re.compile(r'\b(?:can|em|e|minh|de|dang) (?:tru|bay|ban|pass|passs|pas|tl|tly|tli|thanh|ly|ra di|xa|gl|ghep|gia[mn] tai|bo bot)\b|\bxa (?:lu|kho|hang|bay|dan|het|tat|bot)\b|\b(?:tru|bay|gia) (?:gap|bot|het|nhanh|cap|not|bay)\b|'
                    r'\b(?:moi|gl) (?:ae|ace|anh em|cac bac|ca nha|mn|anh chi)\b|\b(?:ib|inb|inbox|nhan|hu|lien he|lh|alo|ghe) (?:e|em|minh|ngay|zalo)\b|\blum\b|\bcon (?:it|vai|may|\d+)\b')
WORD = re.compile(r'[^\W_]+|[+\-?!@#₫]')


def clean(text):
    text = unicodedata.normalize('NFKC', text or '').lower()
    return unicodedata.normalize('NFC', ' '.join(NOISE.sub(' ', text).split()))


def vector(text, source='', known=None):
    """{feature: value}. The wording counts the same for a short and a long post."""
    wording, signs = features(text, source)
    if known is not None:
        wording = [w for w in wording if w in known]
    weight = WORDS/max(1, len(wording))**.5
    return {w: weight for w in wording} | {f: FLAGS for f in signs}


@lru_cache(maxsize=1)
def model():
    data = json.loads(MODEL_PATH.read_text())
    return data['labels'], data['bias'], data['weights'], set(data['vocabulary'].split('\n')) | set(data['weights'])


@lru_cache(maxsize=16384)
def read(text, source=''):
    """(kind, confidence). First offer or request against question or talk, then which of the two."""
    if not re.search(r'\w', clean(text)):
        return 'unsure', 0.0
    labels, bias, weights, known = model()
    total = list(bias)
    for name, value in vector(text, source, known).items():
        for i, w in enumerate(weights.get(name, ())):
            total[i] += w*value
    top = max(total)
    odds = {label: math.exp(t-top) for label, t in zip(labels, total)}
    trade = (odds['offer']+odds['want'])/sum(odds.values())
    pair = ('offer', 'want') if trade >= .5 else ('question', 'talk')
    sure = max(trade, 1-trade)
    return max(pair, key=odds.get) if sure >= SURE else 'unsure', round(sure, 3)


def kind(row):
    return read(row.get('text') or '', row.get('source') or '')[0]


def features(text, source=''):
    """Names of everything the model may look at in one post."""
    shown = clean(text)
    # "sh.ip", "i.b", "th@nh" are written that way to get past Facebook.
    joined = re.sub(r'(?<=[^\W\d_])[.\-_…]+(?=[^\W\d_])', '', shown.replace('th@nh', 'thanh'))
    plain = fold(joined)
    out = set()
    words = [re.sub(r'\d+', '0', w) for w in WORD.findall(plain)]
    for size in (1, 2, 3):
        out.update('w ' + ' '.join(words[i:i+size]) for i in range(len(words)-size+1))
    out.update('a ' + w for w in WORD.findall(joined) if not w.isascii())
    out.update(f'head {n} ' + ' '.join(words[:n]) for n in (1, 2) if len(words) >= n)
    out.update(f'tail {n} ' + ' '.join(words[-n:]) for n in (1, 2) if len(words) >= n)
    return out, flags(shown, plain, words, source) | hints(text)


def hints(text):
    """What the hand-written buying and selling rules say. The model decides how far to trust them."""
    from .. import leads, listener
    return {'f rule ' + str(listener.purpose(text))} | ({'f wanted'} if leads.wanted(text or '') else set())


def flags(shown, plain, words, source):
    found = {'price': bool(PRICE.search(shown) or MONEY.search(plain)), 'phone': bool(PHONE.search(plain)), 'size': bool(SIZE.search(plain)),
             'dims': bool(DIMS.search(plain)), 'count': bool(COUNT.search(plain)), 'asking': bool(ASKING.search(plain)),
             'seeking': bool(SEEKING.search(plain)), 'giving': bool(GIVING.search(plain)), 'tag': '#' in shown, 'sign ' + (sign(shown) or 'none'): True,
             'length %d' % min(6, int(math.log2(len(words)+1))): True,
             'group ' + (source or '').rstrip('/').rsplit('/', 1)[-1]: bool(source)}
    return {'f ' + name for name, on in found.items() if on}
