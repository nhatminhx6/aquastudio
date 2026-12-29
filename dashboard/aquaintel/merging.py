"""One supplier for all the websites and Facebook Pages that share a phone number, for suppliers.py.

Worked out from the saved rows each time they are shown. Nothing is merged or deleted in the store, so a wrong
match is undone by correcting the rows. Suppliers not worth a call are hidden with the reason, never removed.
"""
import re
from datetime import datetime, timedelta, timezone

from .prices import fold

# A number on more places than this belongs to a web builder or a market, not to one farm.
SHARED = 5
QUIET = timedelta(days=180)
VAGUE = ('Tetra khác', 'Hồng mi (chưa rõ loại)')
HOME = re.compile(r'^(?:trang chu|home|homepage|index)$')


def number(text):
    """"+84 983 278 508" and "0983.278.508" are one number."""
    digits = re.sub(r'\D', '', text or '')
    return re.sub(r'^(?:0084|84)(?=\d{9,10}$)', '0', digits)


def title(text):
    """The name in a browser title: "Trang Chủ - Châu Tống Fish Farm" is "Châu Tống Fish Farm"."""
    parts = [p.strip() for p in re.split(r'\s+[-–—|]\s+', text) if p.strip()]
    return next((p for p in parts if not HOME.match(fold(p))), text)


def together(rows):
    """Rows that share a phone, or a website and the Page it links to."""
    owner = list(range(len(rows)))

    def top(n):
        while owner[n] != n:
            n = owner[n]
        return n
    places = {}
    for n, row in enumerate(rows):
        for phone in {number(p) for p in row.get('phones', [])}-{''}:
            places.setdefault(phone, []).append(n)
        page = row['url'] if row['page'] else row.get('facebook')
        if page:
            places.setdefault(page, []).append(n)
    for key, members in places.items():
        if key.startswith('0') and len(members) > SHARED:
            continue
        for n in members[1:]:
            first, second = sorted((top(members[0]), top(n)))
            owner[second] = first
    groups = {}
    for n, row in enumerate(rows):
        groups.setdefault(top(n), []).append(row)
    return list(groups.values())


def one(rows, names, now):
    """The supplier behind some websites and Pages."""
    sites, pages = [r for r in rows if not r['page']], [r for r in rows if r['page']]
    read = [p for p in pages if p.get('name')]
    counts = {}
    for row in rows:
        for phone in dict.fromkeys(number(p) for p in row.get('phones', [])):
            counts[phone] = counts.get(phone, 0)+1
    goods, seen = [], set()
    for good in (g for s in sites for g in s.get('goods', [])):
        key = good['fish'], fold(good['name']), good['price']
        if key not in seen:
            seen.add(key)
            goods.append(good)
    order = {name: n for n, name in enumerate(names)}
    has = {f for r in rows for f in r.get('fish', [])}
    last = max((p['last_post'] for p in read if p['last_post']), default='')
    found = dict(
        # The oldest row names the supplier, so the key stays the same when more places are found.
        key=min(rows, key=lambda r: (r['first'], r['url']))['url'],
        first=min(r['first'] for r in rows),
        name=read[0]['name'] if read else title(sites[0]['name']) if sites else pages[0]['url'],
        wholesale=any(r.get('wholesale') or r['page'] and r.get('proof') for r in rows),
        proofs=[dict(text=r['proof'], url=r.get('proof_url') or r['url']) for r in rows if r.get('proof')],
        phones=sorted(counts, key=lambda p: -counts[p]), fish=[n for n in names if n in has],
        goods=sorted(goods, key=lambda g: (order.get(g['fish'], 99), g['price'] or 0)),
        least=next((s['least'] for s in sites if s.get('least')), ''), left=sum(s.get('left', 0) for s in sites),
        sites=[s['url'] for s in sites], pages=[dict(url=p['url'], name=p.get('name', '')) for p in pages], last_post=last)
    found['hidden'] = why_hidden(found, sites, pages, read, now)
    return found


def why_hidden(found, sites, pages, read, now):
    if len(read) < len(pages) or any(not s.get('read_on') for s in sites):
        return ''     # Not read yet, so nothing can be held against it.
    if not found['phones']:
        return 'không có số điện thoại'
    if not sites and found['last_post'] and now-datetime.fromisoformat(found['last_post']) > QUIET:
        return 'Page không thấy bài mới hơn 6 tháng'
    if not found['wholesale'] and not set(found['fish'])-set(VAGUE):
        return 'không ghi bán sỉ, không thấy cá anh cần'
    return ''


def suppliers(sites, pages, names, now=None):
    """Every supplier, the ones most worth a call first."""
    rows = [dict(r, page=False) for r in sites]+[dict(r, page=True) for r in pages]
    found = [one(group, names, now or datetime.now(timezone.utc)) for group in together(rows)]

    def rank(s):
        wanted = set(s['fish'])-set(VAGUE)
        ready = {g['fish'] for g in s['goods'] if g['stock'] is not False}-set(VAGUE)
        return bool(s['hidden']), not s['wholesale'], -len(ready), -len(wanted), fold(s['name'])
    return sorted(found, key=rank)
