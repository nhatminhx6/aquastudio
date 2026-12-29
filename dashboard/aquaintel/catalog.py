"""Reads the inner pages of a farm's website and its public Facebook Page, for suppliers.py.

The sitemap lists every product of most shops, so only pages about the wanted fish are opened. A price is taken from
the data a shop publishes for search engines, never guessed from the text. It is the listed price, not the wholesale one.
Facebook is read as a guest, a few Pages per run. When Facebook asks for a login, the run stops there.
"""
import json
import os
import re
import subprocess
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

from .classification.context import aligned
from .prices import fold
from .refine import phones

PER_FISH, PER_SITE, SITEMAPS = 6, 24, 6
PAGES = 10
GROUPED = re.compile(r'/(?:category|danh-muc[\w-]*|collections?|product-category|chuyen-muc)/')
# Food, medicine and articles carry fish names too.
NOT_FISH = re.compile(r'\b(?:thuc an|cam (?:ca|cho|hat)|thuoc|vitamin|tep|cay|phan nen|cach|nuoi|ky thuat|benh|tin tuc|la gi|kinh nghiem|\d+ ?(?:g|gr|ml|kg))\b')
OFFER = re.compile(r'\b(?:nguon nhap si|nhap si|gia si|ban si|mua si|bao gia si|chinh sach si|dai ly)\b')
CONTACT = re.compile(r'^(?:lien he|contact|gioi thieu|about us|about)$')
LEAST = re.compile(r'\b(?:don|mua|lay|dat|nhap|si) (?:hang |si )?(?:toi thieu|tu|tren) \d+[^\n]{0,60}|\btoi thieu \d+[^\n]{0,60}')


def words_of(url):
    """What an address says: ".../san-pham/ca-hong-mi-an-do/" is "ca hong mi an do"."""
    last = unquote(urlsplit(url).path).rstrip('/').rsplit('/', 1)[-1]
    return ' '.join(re.sub(r'\.html?$', '', fold(last)).replace('_', '-').split('-')).strip()


def quote(shown, start, end, room=90):
    """The line around some words, shortened between words."""
    left = shown.rfind('\n', 0, start)+1
    right = shown.find('\n', end)
    line, at = shown[left:right if right >= 0 else len(shown)], start-left
    first, last = max(at-room, 0), min(at+(end-start)+room, len(line))
    if first:
        first = line.find(' ', first, at)+1 or first
    if last < len(line):
        last = max(line.rfind(' ', at+(end-start), last), at+(end-start))
    return ('…' if first else '')+line[first:last].strip()+('…' if last < len(line) else '')


def money(value):
    """đồng as a whole number: "45000", "60000.0", "130.000"."""
    text = str(value or '').strip()
    if re.fullmatch(r'\d{1,3}(?:[.,]\d{3})+', text):
        return int(re.sub(r'\D', '', text))
    return round(float(text)) if re.fullmatch(r'\d+(?:\.\d+)?', text) else None


class Goods(HTMLParser):
    """The machine-readable part of a product page."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.data, self.meta, self.marks, self.title, self.into = [], {}, {}, '', None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'script' and (attrs.get('type') or '').lower() == 'application/ld+json':
            self.data.append('')
            self.into = 'data'
        elif tag == 'h1' and not self.title:
            self.into = 'title'
        elif attrs.get('itemprop') in ('price', 'priceCurrency', 'availability'):
            mark, value = attrs['itemprop'], attrs.get('content') or attrs.get('href')
            if value:
                self.marks.setdefault(mark, value)
            elif mark not in self.marks:
                self.marks[mark], self.into = '', mark
        if tag == 'meta' and attrs.get('content'):
            self.meta.setdefault((attrs.get('property') or attrs.get('name') or '').lower(), attrs['content'])

    def handle_endtag(self, tag):
        self.into = None

    def handle_data(self, data):
        if self.into == 'data':
            self.data[-1] += data
        elif self.into == 'title':
            self.title += data
        elif self.into:
            self.marks[self.into] += data.strip()


def nodes(value):
    if isinstance(value, list):
        for part in value:
            yield from nodes(part)
    elif isinstance(value, dict):
        yield value
        yield from nodes(value.get('@graph', []))


def product(markup):
    """dict(name, price, top, stock) of a product page, or None. top is set when sizes have different prices."""
    page = Goods()
    page.feed(markup)
    page.close()
    name = ' '.join((page.title or page.meta.get('og:title', '')).split())
    for raw in page.data:
        try:
            found = [n for n in nodes(json.loads(raw, strict=False)) if n.get('@type') == 'Product' or 'Product' in (n.get('@type') or [])]
        except (ValueError, RecursionError):
            continue
        for item in found[:1]:
            low, top, stock = [], [], ''
            for offer in nodes(item.get('offers', [])):
                if offer.get('priceCurrency', 'VND') != 'VND':
                    continue
                stock = stock or str(offer.get('availability', ''))
                now = [s for s in nodes(offer.get('priceSpecification', [])) if 'ListPrice' not in str(s.get('priceType', ''))
                       and s.get('priceCurrency', 'VND') == 'VND']
                now = [p for p in (money(s.get('price')) for s in now) if p]
                one = money(offer.get('price')) or money(offer.get('lowPrice')) or (min(now) if now else None)
                if one:
                    low.append(one)
                    top.append(money(offer.get('highPrice')) or one)
            return told(item.get('name') or name, min(low, default=None), max(top, default=None), stock)
    meta = page.meta
    price = meta.get('product:price:amount') or meta.get('og:price:amount') or page.marks.get('price')
    unit = meta.get('product:price:currency') or meta.get('og:price:currency') or page.marks.get('priceCurrency') or 'VND'
    if not price or unit.strip() != 'VND':
        return None
    return told(name, money(price), None, page.marks.get('availability') or meta.get('product:availability', ''))


def told(name, price, top, stock):
    stock = stock.lower().replace(' ', '')
    return dict(name=' '.join(str(name).split())[:160], price=price or None, top=top if price and top and top > price else None,
                stock=False if re.search('outofstock|soldout|oos', stock) else True if 'instock' in stock else None)


def wanted(text, fish):
    """The fish a product name is about."""
    plain = fold(text)
    if NOT_FISH.search(plain):
        return None
    return next((name for name, words in fish.items() if words.search(plain)), None)


def listed(home, robots, fetch):
    """Addresses in the sitemaps of a site. Pictures are left out."""
    host = urlsplit(home).hostname
    queue = [line.split(':', 1)[1].strip() for line in robots.splitlines() if line.lower().startswith('sitemap:')] or [urljoin(home, '/sitemap.xml')]
    seen, found = set(), []
    while queue and len(seen) < SITEMAPS:
        url = queue.pop(0)
        if url in seen or urlsplit(url).hostname != host:
            continue
        seen.add(url)
        try:
            _, text = fetch(url)
        except ValueError:
            continue
        links = [link.strip().replace('&amp;', '&') for link in re.findall(r'<loc>\s*(?:<!\[CDATA\[)?([^<\]]+)', text)]
        if '<sitemapindex' in text:
            # Products first, articles never.
            links = [x for x in links if not re.search(r'post-|blog|faq|brand|tag|author|pa_|image', x.rsplit('/', 1)[-1])]
            queue += sorted(links, key=lambda x: 'product' not in x)
        else:
            found += [x for x in links if urlsplit(x).hostname == host]
    return found


def explore(home, robots, allowed, fetch, page_of, fish, links=(), pause=1):
    """Goods, wholesale words and phones from the inner pages of one site.

    page_of(url, markup) reads the visible words; it returns dict(text, links).
    """
    host = urlsplit(home).hostname
    known, queue, about = {home}, [], []

    def note(url, front=False):
        url = url.split('#')[0]
        parts = urlsplit(url)
        if url in known or parts.scheme not in ('http', 'https') or parts.hostname != host or not allowed(url):
            return
        if re.search(r'\.(?:jpe?g|png|webp|gif|pdf|zip|svg)$', parts.path, re.I) or 'add-to-cart' in parts.query:
            return
        said = words_of(url)
        name = wanted(said, fish)
        if name:
            known.add(url)
            queue.insert(0, (url, name)) if front else queue.append((url, name))
        elif OFFER.search(said) or CONTACT.search(said):
            known.add(url)
            about.append(url)

    for url in (*listed(home, robots, fetch), *(urljoin(home, x) for x in links)):
        note(url)
    # Product pages before lists of products, which repeat them.
    queue.sort(key=lambda x: (bool(GROUPED.search(x[0])), list(fish).index(x[1])))
    about.sort(key=lambda x: not OFFER.search(words_of(x)))
    goods, count, opened, missed = {}, {}, 0, 0
    result = dict(proof='', proof_url='', least='', phones=[])
    for url in about[:3]:
        opened += 1
        try:
            final, markup = fetch(url)
        except ValueError:
            missed += 1
            continue
        shown, plain = aligned(page_of(final, markup)['text'])
        result['phones'] += [digits for *_, digits in phones(plain)]
        said = re.search(r'\b(?:gia si|ban si|cung cap si|si le|nhap si|ca canh si|mua si|bao gia si)\b', plain)
        if said and not result['proof']:
            result.update(proof=quote(shown, *said.span()), proof_url=final)
        least = LEAST.search(plain)
        if least and not result['least']:
            result['least'] = shown[least.start():least.end()].strip()
        time.sleep(pause)
    while queue and opened < PER_SITE:
        url, name = queue.pop(0)
        if count.get(name, 0) >= PER_FISH:
            continue
        opened += 1
        try:
            final, markup = fetch(url)
        except ValueError:
            missed += 1
            continue
        time.sleep(pause)
        item = None if GROUPED.search(final) else product(markup)
        if not item:
            for link in page_of(final, markup)['links']:
                note(urljoin(final, link), front=True)
            continue
        # The page decides which fish it is, the address was only a hint.
        name = wanted(item['name'], fish)
        plain = fold(page_of(final, markup)['text'])
        if not name or 'chưa rõ' in name and re.search(r'\bkiem koi\b|\bhong kiem\b', plain):
            continue
        key = (item['name'], item['price'])
        if key not in goods:
            goods[key] = dict(item, fish=name, url=final)
            count[name] = count.get(name, 0)+1
    result.update(goods=sorted(goods.values(), key=lambda g: (g['fish'], g['price'] or 0)), opened=opened, missed=missed,
                  left=sum(count.get(name, 0) < PER_FISH for _, name in queue))
    return result


def facebook_page(url):
    """The plain address of a Page or public profile, or None for posts, groups and share buttons."""
    parts = urlsplit(url)
    host = (parts.hostname or '').lower()
    if parts.scheme not in ('http', 'https') or not re.fullmatch(r'(?:(?:www|m|web|vi-vn)\.)?(?:facebook|fb)\.com', host):
        return None
    if parts.path.rstrip('/') == '/profile.php':
        ident = parse_qs(parts.query).get('id', [''])[0]
        return f'https://www.facebook.com/profile.php?id={ident}' if re.fullmatch(r'\d{5,20}', ident) else None
    named = re.fullmatch(r'/(?:pg/)?([\w.-]{3,100})/?', parts.path) or re.fullmatch(r'/((?:p|people)/[^/]{1,150}(?:/\d+)?)/?', parts.path)
    if not named or named[1].lower() in {'groups', 'share', 'sharer', 'sharer.php', 'login', 'watch', 'reel', 'photo', 'marketplace', 'events', 'plugins', 'dialog', 'tr', 'pages'}:
        return None
    return f'https://www.facebook.com/{named[1]}/'


def newest_node(home=None, least=20):
    """A Node.js that Playwright accepts. The first one on the PATH is often an old one, and an app opened from Finder
    or at login sees neither Homebrew nor nvm."""
    home = home or Path.home()
    places = [Path(p)/'node' for p in (*os.getenv('PATH', '').split(os.pathsep), '/opt/homebrew/bin', '/usr/local/bin') if p]
    for folder, pattern in ((Path('/opt/homebrew/opt'), 'node*/bin/node'), (Path('/usr/local/opt'), 'node*/bin/node'),
                            (home/'.nvm/versions/node', '*/bin/node')):
        places += sorted(folder.glob(pattern), key=lambda p: [int(n) for n in re.findall(r'\d+', str(p.relative_to(folder)))], reverse=True)
    for place in dict.fromkeys(places):
        if not os.access(place, os.X_OK):
            continue
        try:
            said = subprocess.run([str(place), '-v'], capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.TimeoutExpired):
            continue
        if (found := re.match(r'v(\d+)', said)) and int(found[1]) >= least:
            return str(place)
    return None


def facebook(urls, run=None):
    """{url: raw words of the Page} and the reason for stopping early, if any."""
    urls = list(urls)[:PAGES]
    if not urls:
        return {}, ''
    if os.getenv('CODEX_SANDBOX_NETWORK_DISABLED') == '1':
        return {}, 'Phiên này không có mạng.'
    node = newest_node()
    if not node:
        return {}, 'Máy chưa có Node.js từ bản 20 nên chưa đọc được Page Facebook.'
    command = [node, str(Path(__file__).with_name('page.cjs')), json.dumps(urls)]
    try:
        done = (run or subprocess.run)(command, capture_output=True, text=True, timeout=60+60*len(urls))
        lines, why = done.stdout, done.stderr.strip()[-300:]
    except subprocess.TimeoutExpired:
        return {}, 'Đọc Page quá lâu, đã dừng.'
    found = {}
    for line in lines.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get('url') in urls:
            found[row['url']] = row
    return found, why


def page_facts(row, fish, wholesale):
    """What a Page says: name, phones, fish and the day of its newest visible post."""
    posts = [p for p in row.get('posts', []) if p.get('text')]
    shown, plain = aligned('\n'.join([row.get('about', ''), *(p['text'] for p in posts)]))
    said = wholesale.search(plain)
    dates = sorted(p['published_at'] for p in row.get('posts', []) if p.get('published_at'))
    return dict(name=' '.join(row.get('name', '').split())[:120], phones=list(dict.fromkeys(d for *_, d in phones(plain)))[:5],
                proof=quote(shown, *said.span()) if said else '',
                fish=[name for name, words in fish.items() if words.search(plain)],
                last_post=dates[-1] if dates else '', posts=len(posts))
