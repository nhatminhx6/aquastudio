"""Rules the app writes for itself, from what the AI read and from what the user corrected by hand.

A lesson is a phrase that names a group of goods ("than sạch" is materials) or a way of writing thousands ("200ca").
Every lesson is worked out again from all the evidence each time, so a later correction or a different AI answer
removes a wrong one. It is used only when it passes the exam: enough separate posts, nearly all agreeing, and no
clash with posts that the built-in rules already understand. Lessons fill gaps; they never change a known label.
"""
import json
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
from functools import lru_cache

from .classification.context import aligned
from .refine import blank, money, phones

VOTES = 3           # Separate wordings that must agree. A product name typed by the user counts as this many.
AGREE = .9          # Share of the evidence that must agree.
KNOWN = .7          # Share of already understood posts with this phrase that must be in the same group.
UNITS = frozenset('cm mm m w v l li ly lit kg g gam gr h con be em cai chiec bo cap tui goi hop lon chai cay chau bui met cuon tam mieng '
                  'ngay thang nam tuoi tang size sz nac cap mau loai k tr trieu nghin ngan xi cu lua ka cong suat vong lop ngon nhanh cum'.split())
SCALES = (1000, 100_000, 1_000_000)


@lru_cache(maxsize=16384)
def tokens(text):
    plain = aligned(text or '')[1]
    return tuple(re.findall(r'\w+', blank(plain, phones(plain))))


def phrases(words):
    """One to three words in a row, without numbers and single letters at either end."""
    good = [len(w) > 1 and not any(c.isdigit() for c in w) for w in words]
    return {' '.join(words[i:i+n]) for n in (1, 2, 3) for i in range(len(words)-n+1)
            if good[i] and good[i+n-1] and (n > 1 or len(words[i]) > 3)}


@lru_cache(maxsize=16384)
def _said(text):
    return frozenset(phrases(tokens(text)))


def wording(text):
    return ' '.join(tokens(text))


def suffix(written, price):
    m = re.fullmatch(r'(\d+)\s*([a-z]{1,6})', aligned(written or '')[1].strip())
    if m and price and m[2] not in UNITS and int(m[1]) and price % int(m[1]) == 0 and price//int(m[1]) in SCALES:
        return m[2], price//int(m[1])


def study(rows, banned=frozenset()):
    """{'group': {phrase: (group, votes)}, 'price': {suffix: (scale, votes)}} from classified rows."""
    votes, voters, scales, seen_suffix = defaultdict(Counter), set(), defaultdict(Counter), Counter()
    known, total = defaultdict(Counter), Counter()
    texts = set()
    for row in rows:
        text, label = row.get('text') or '', row.get('classification') or {}
        key = wording(text)
        if not key or key in texts:     # The same wording posted again is not new evidence.
            continue
        texts.add(key)
        groups = [c for c in label.get('categories') or [] if c not in ('unknown', 'other')]
        if label.get('method') == 'local' and groups:
            for phrase in _said(text):
                total[phrase] += 1
                known[phrase].update(groups)
        cast = {}
        for item in row.get('ai_items') or []:
            if item['category'] != 'other':
                for phrase in phrases(tokens(item['name'])):
                    cast.setdefault(phrase, {})[item['category']] = 1
        if label.get('method') == 'manual' and groups:
            # The user outranks the AI on the same post.
            cast = {phrase: {c: 1 for c in groups} for phrase in _said(text)} if len(groups) == 1 else {}
            for entity in label.get('entities') or []:
                if entity.get('category') in groups:
                    for phrase in [' '.join(tokens(entity.get('name') or ''))]:
                        if phrase in phrases(tuple(phrase.split())) and phrase in _said(text):
                            cast[phrase] = {entity['category']: VOTES}
        for phrase, given in cast.items():
            votes[phrase].update(given)
        if row.get('ai_items'):
            found = {s for i in row['ai_items'] if (s := suffix(i.get('written'), i.get('price')))}
            for s, scale in found:
                scales[s][scale] += 1
            plain = aligned(text)[1]
            for s in {m[1] for m in re.finditer(r'(?<![\w.,])\d+\s*([a-z]{1,6})(?!\w)', blank(plain, phones(plain)))}:
                seen_suffix[s] += 1
    learned = {}
    for phrase, given in votes.items():
        group, n = given.most_common(1)[0]
        if (n >= VOTES and n >= AGREE*sum(given.values()) and ('group', phrase) not in banned
                and (not total[phrase] or known[phrase][group] >= KNOWN*total[phrase])):
            learned[phrase] = (group, n)
    # "than sạch" says nothing new next to "than" when both name the same group.
    learned = {p: v for p, v in learned.items() if not any(q != p and q in learned and learned[q][0] == v[0] for q in phrases(tuple(p.split())))}
    prices = {}
    for s, given in scales.items():
        scale, n = given.most_common(1)[0]
        if n >= VOTES and len(given) == 1 and n >= AGREE*seen_suffix[s] and ('price', s) not in banned:
            prices[s] = (scale, n)
    return dict(group=learned, price=prices)


def groups_of(text, lessons):
    found = _said(text or '') & lessons['group'].keys()
    return sorted({lessons['group'][p][0] for p in found})


def fill_label(label, text, lessons):
    if label.get('method') != 'local' or label.get('categories', ['unknown']) != ['unknown'] or not lessons['group']:
        return label
    groups = groups_of(text, lessons)
    return dict(label, categories=groups, method='learned', quality='review') if groups else label


def read_prices(text, lessons):
    if not lessons['price'] or not text:
        return []
    plain = aligned(text)[1]
    rule = r'(?<![\w.,/-])(\d{1,4})\s*(' + '|'.join(map(re.escape, lessons['price'])) + r')(?!\w)'
    values = [int(m[1])*lessons['price'][m[2]][0] for m in re.finditer(rule, blank(plain, phones(plain)))]
    return list(dict.fromkeys(money(v) for v in values if 5000 <= v <= 200_000_000))


class Lessons:
    """Saved next to the AI answers, with one line of progress per study."""
    def __init__(self, path):
        self.path = path

    def connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=15)
        db.execute('CREATE TABLE IF NOT EXISTS lessons(kind TEXT, phrase TEXT, value TEXT, votes INTEGER, at TEXT, PRIMARY KEY(kind,phrase))')
        db.execute('CREATE TABLE IF NOT EXISTS banned(kind TEXT, phrase TEXT, PRIMARY KEY(kind,phrase))')
        db.execute('CREATE TABLE IF NOT EXISTS progress(day TEXT PRIMARY KEY, posts INTEGER, grouped INTEGER, offers INTEGER, priced INTEGER, lessons INTEGER)')
        return db

    def read(self):
        lessons = dict(group={}, price={})
        if self.path.is_file():
            with closing(self.connect()) as db:
                for kind, phrase, value, votes in db.execute('SELECT kind,phrase,value,votes FROM lessons'):
                    lessons[kind][phrase] = json.loads(value), votes
        return lessons

    def update(self, rows):
        """Study all rows again. Returns how many lessons are new and how many were dropped."""
        with closing(self.connect()) as db, db:
            banned = frozenset(db.execute('SELECT kind,phrase FROM banned'))
            fresh = {(k, p): v for k, found in study(rows, banned).items() for p, v in found.items()}
            old = {(k, p): at for k, p, at in db.execute('SELECT kind,phrase,at FROM lessons')}
            now = datetime.now(timezone.utc).isoformat()
            db.execute('DELETE FROM lessons')
            db.executemany('INSERT INTO lessons VALUES (?,?,?,?,?)', [(k, p, json.dumps(v), n, old.get((k, p), now)) for (k, p), (v, n) in fresh.items()])
        return len(fresh.keys()-old.keys()), len(old.keys()-fresh.keys())

    def note(self, rows):
        """How much the app understands today."""
        offers = [r for r in rows if r['facts']['kind'] == 'offer']
        with closing(self.connect()) as db, db:
            db.execute('INSERT OR REPLACE INTO progress VALUES (?,?,?,?,?,(SELECT count(*) FROM lessons))', (
                datetime.now().date().isoformat(), len(rows), sum('unknown' not in r['market_categories'] for r in rows),
                len(offers), sum(bool(r['prices'] or r['offers']) for r in offers)))

    def report(self):
        if not self.path.is_file():
            return dict(lessons=[], progress=[])
        with closing(self.connect()) as db:
            names = ('kind', 'phrase', 'value', 'votes', 'at')
            days = ('day', 'posts', 'grouped', 'offers', 'priced', 'lessons')
            return dict(lessons=[dict(zip(names, r)) | dict(value=json.loads(r[2])) for r in db.execute('SELECT * FROM lessons ORDER BY at DESC,votes DESC,phrase')],
                        progress=[dict(zip(days, r)) for r in db.execute('SELECT * FROM progress ORDER BY day DESC LIMIT 14')])

    def ban(self, kind, phrase):
        with closing(self.connect()) as db, db:
            if not db.execute('DELETE FROM lessons WHERE kind=? AND phrase=?', (kind, phrase)).rowcount:
                raise ValueError('Mục này không còn trong danh sách.')
            db.execute('INSERT OR IGNORE INTO banned VALUES (?,?)', (kind, phrase))
