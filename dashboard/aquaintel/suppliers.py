"""Finds wholesale fish farms outside the Facebook groups, for the shop to call.

Google Maps and web search only point at places. What is saved is read from the farm's own website, because Google
allows keeping nothing but the place id. A shop on Maps without a website is printed during the run, and only its
id is kept. Nothing here contacts anyone, and wholesale is claimed only where the site says so in its own words.

    python -m aquaintel.suppliers key maps     save the Google Maps key (or: key web, for Brave Search)
    python -m aquaintel.suppliers find         search, then read the websites found
    python -m aquaintel.suppliers find --try   the same without saving
    python -m aquaintel.suppliers read         open the inner pages and Facebook Pages of what was found
    python -m aquaintel.suppliers add LINK     keep a website or Facebook Page found by hand
    python -m aquaintel.suppliers list         what was found so far
"""
import argparse
import fcntl
import getpass
import ipaddress
import json
import os
import re
import socket
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, nullcontext
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

from . import catalog, merging
from .classification.context import aligned
from .prices import fold
from .refine import phones

ROOT = Path(__file__).resolve().parents[1]
AGENT = 'Mozilla/5.0 (compatible; SupplierFinder/1.0)'
KEYS = {'maps': 'GOOGLE_MAPS_API_KEY', 'web': 'BRAVE_SEARCH_API_KEY'}
# Both services give about 1,000 free calls a month. Stopping earlier keeps the bill at zero.
MONTHLY = 900
LARGEST = 3_000_000
SAIGON = {'latitude': 10.85, 'longitude': 106.65}
PLACES = ('trại cá cảnh', 'vựa cá cảnh', 'bán sỉ cá cảnh', 'trại cá kiểng', 'cá thủy sinh sỉ lẻ')
WEB = ('trại cá cảnh bán sỉ TPHCM', 'cá cảnh giá sỉ cho cửa hàng', 'nguồn sỉ cá thủy sinh toàn quốc', 'vựa cá cảnh sỉ lẻ')
WANTED = ('hồng mi Ấn Độ', 'hồng mi bóng đêm', 'Congo tetra', 'red cherry tetra', 'phượng hoàng', 'pleco')
# Read by hand on 29/12/2026. They are visited again on every run.
SEEDS = ('https://chautongfishfarm.com/', 'https://peguppy.com/', 'https://cacanhthienduc.com/',
         'https://cacanhthuysinhtrungtin.com/', 'https://www.htaquarium.com/')
# Markets, social networks and articles are not a farm's own website.
SKIP = ('facebook.com', 'fb.com', 'youtube.com', 'tiktok.com', 'instagram.com', 'zalo.me', 'shopee.vn', 'lazada.vn', 'tiki.vn',
        'sendo.vn', 'chotot.com', 'muaban.net', 'google.com', 'wikipedia.org', 'pinterest.com', 'toplist.vn', 'mytour.vn',
        'yellowpages.vn', 'trangvangvietnam.com', 'alibaba.com', 'tinhte.vn', 'linkedin.com', 'x.com', 'twitter.com')
WHOLESALE = re.compile(r'\b(?:(?:gia|ban|mua|bo|nhap|khach|cung cap|bao gia|nguon|hang|chuyen|phan phoi) si|si (?:va |& ?|, ?|/ ?|- ?)?le|le (?:va |& ?|, ?|/ ?|- ?)?si)\b')
FISHY = re.compile(r'\b(?:ca canh|ca kieng|ca thuy sinh|guppy|aquarium|trai ca|betta)\b')
# A plain "hồng mi" may be the cheap red-eyed swordtail (kiếm koi), so it is named as unclear.
FISH = {
    'Hồng mi bóng đêm': r'hong m[iy] bong dem|filamentos\w+|\bfila\b',
    'Hồng mi Ấn Độ': r'hong m[iy] an\b|\bdenison\w*',
    'Hồng mi (chưa rõ loại)': r'hong m[iy]\b(?! (?:an\b|bong dem|koi|kiem))(?!.*\b(?:sword|koi|denison)\w*)',
    'Congo tetra': r'\bcong+o\b',
    'Red cherry tetra': r'red ?cherry tetra|cherry red congo',
    'Phượng hoàng': r'\bca phuong hoang\b(?! peru)|^phuong hoang\b(?! peru)|\bphuong hoang (?:lam|vang|ngu sac|lua|bung lua)\b|\bramirezi\b',
    'Pleco / lau kiếng': r'\bpleco\w*|(?<!anh vu )\blau ki[e]?n[gh]\b|\bca ty ba\b(?! buom)',
    # Last, since many shops have dozens of them.
    'Tetra khác': r'(?<!cherry )(?<!congo )\btetra\b|\bca neon\b',
}
FISH = {name: re.compile(words) for name, words in FISH.items()}


class Stop(ValueError):
    """Nothing more can be asked of this service in this run."""


def public(url):
    """The address, when it is an ordinary website on the Internet."""
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password or parts.port not in (None, 80, 443):
        raise ValueError('Link không hợp lệ.')
    try:
        found = {row[4][0] for row in socket.getaddrinfo(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        raise ValueError('Không tìm thấy tên miền.') from None
    if not all(ipaddress.ip_address(ip.split('%')[0]).is_global for ip in found):
        raise ValueError('Link trỏ vào mạng nội bộ.')
    return url


class Careful(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, public(newurl))


def get(url):
    """(final address, text) of a public page."""
    try:
        with build_opener(Careful()).open(Request(public(url), headers={'User-Agent': AGENT, 'Accept-Language': 'vi'}), timeout=20) as reply:
            raw = reply.read(LARGEST)
            return reply.geturl(), raw.decode(reply.headers.get_content_charset() or 'utf8', 'replace')
    except HTTPError as error:
        raise ValueError(f'Web trả lỗi {error.code}.') from None
    except (LookupError, OSError, URLError):
        raise ValueError('Không mở được web.') from None


def ask(request, service):
    """JSON from a search service. Its key is in a header and never reaches a message."""
    try:
        with build_opener().open(request, timeout=20) as reply:
            return json.load(reply)
    except HTTPError as error:
        why = {400: 'từ chối yêu cầu, kiểm tra khóa', 401: 'khóa sai', 403: 'khóa chưa được bật cho dịch vụ này',
               422: 'từ chối yêu cầu, kiểm tra khóa', 429: 'hết lượt'}.get(error.code, f'lỗi {error.code}')
        raise Stop(f'{service}: {why}.') from None
    except (OSError, URLError, ValueError):
        raise Stop(f'{service}: không kết nối được.') from None


def maps(words, key, page=None):
    """One page of Google Maps results around Sài Gòn."""
    body = dict(textQuery=words, languageCode='vi', regionCode='VN', pageSize=20,
                locationBias={'circle': {'center': SAIGON, 'radius': 50000}})
    if page:
        body['pageToken'] = page
    fields = 'nextPageToken,'+','.join('places.'+f for f in ('id', 'displayName', 'formattedAddress', 'nationalPhoneNumber', 'websiteUri', 'businessStatus'))
    return ask(Request('https://places.googleapis.com/v1/places:searchText', json.dumps(body).encode(),
                       {'Content-Type': 'application/json', 'X-Goog-Api-Key': key, 'X-Goog-FieldMask': fields}), 'Google Maps')


def web(words, key):
    data = ask(Request('https://api.search.brave.com/res/v1/web/search?'+urlencode(dict(q=words, count=20, country='ALL', search_lang='vi')),
                       headers={'Accept': 'application/json', 'X-Subscription-Token': key}), 'Brave Search')
    return [r['url'] for r in (data.get('web') or {}).get('results', []) if isinstance(r.get('url'), str)]


def host(url):
    return (urlsplit(url).hostname or '').lower().removeprefix('www.')


def own_site(url):
    """The home page behind a link, or None for markets and social networks."""
    name = host(url)
    if urlsplit(url).scheme not in ('http', 'https') or '.' not in name or any(name == s or name.endswith('.'+s) for s in SKIP):
        return None
    return f'https://{urlsplit(url).hostname.lower()}/'


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.words, self.links, self.title, self.hidden, self.inside = [], [], '', None, False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self.hidden:
            return
        if tag in ('script', 'style', 'noscript', 'template'):
            self.hidden = tag
        elif tag == 'title' and not self.title:
            self.inside = True
        elif tag == 'a' and attrs.get('href'):
            self.links.append(attrs['href'].strip())
        elif tag == 'meta' and (attrs.get('name') or '').lower() == 'description':
            self.words.append((attrs.get('content') or '')+'\n')

    def handle_endtag(self, tag):
        if tag == self.hidden:
            self.hidden = None
        if tag == 'title':
            self.inside = False
        if tag not in ('a', 'b', 'strong', 'em', 'i', 'span', 'font'):
            self.words.append('\n')

    def handle_data(self, data):
        if self.hidden:
            return
        if self.inside:
            self.title += data
        self.words.append(data)


def parsed(url, markup):
    page = Page()
    page.feed(markup)
    page.close()
    return page, re.sub(r'[^\S\n]+', ' ', ''.join(page.words))


def read(url, markup):
    """What a website says about itself, or None when it is not about aquarium fish."""
    page, text = parsed(url, markup)
    shown, plain = aligned(text)
    if len(FISHY.findall(plain)) < 2:
        return None
    said = WHOLESALE.search(plain)
    numbers = [digits for *_, digits in phones(plain)]
    numbers += [re.sub(r'^\+?84', '0', re.sub(r'[^\d+]', '', link[4:])) for link in page.links if link.lower().startswith('tel:')]
    proof = ''
    if said:
        start, end = shown.rfind('\n', 0, said.start())+1, shown.find('\n', said.end())
        proof = shown[max(start, said.start()-80):min(end if end >= 0 else len(shown), said.end()+80)].strip()
    pages = list(filter(None, (catalog.facebook_page(urljoin(url, link)) for link in page.links)))
    return dict(url=url, name=(' '.join(page.title.split()) or host(url))[:120], wholesale=bool(said), proof=proof,
                phones=[n for n in dict.fromkeys(numbers) if re.fullmatch(r'0\d{9,10}', n)][:5],
                fish=[name for name, words in FISH.items() if words.search(plain)], facebook=pages[0] if pages else '')


def rules_of(url, fetch):
    """robots.txt as text, and what it lets a program open. Sites that ask robots to stay out are left alone."""
    try:
        _, text = fetch(urljoin(url, '/robots.txt'))
    except ValueError:
        text = ''
    rules = RobotFileParser()
    rules.parse(text.splitlines())
    if not rules.can_fetch(AGENT, url):
        raise ValueError('Web không cho đọc tự động.')
    return text, lambda link: rules.can_fetch(AGENT, link)


def visit(url, fetch=get):
    """The farm behind a home page."""
    rules_of(url, fetch)
    return read(*fetch(url))


def deepen(url, fetch=get, pause=1):
    """Goods and wholesale words from the inner pages of a site."""
    robots, allowed = rules_of(url, fetch)
    final, markup = fetch(url)

    def page_of(address, text):
        page, words = parsed(address, text)
        return dict(text=words, links=page.links)
    return catalog.explore(final, robots, allowed, fetch, page_of, FISH, page_of(final, markup)['links'], pause)


def opened(path):
    if path != ':memory:':
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=15)
    db.executescript('''CREATE TABLE IF NOT EXISTS sites(host TEXT PRIMARY KEY, payload TEXT NOT NULL, first TEXT NOT NULL, last TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS places(id TEXT PRIMARY KEY, first TEXT NOT NULL, last TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS pages(url TEXT PRIMARY KEY, payload TEXT NOT NULL, first TEXT NOT NULL, last TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS calls(service TEXT, month TEXT, count INTEGER NOT NULL, PRIMARY KEY(service, month));''')
    return db


def turn(path):
    """The right to search, held until the returned file is closed. Only one search runs at a time on a Mac."""
    path.parent.mkdir(parents=True, exist_ok=True)
    file = open(path.with_suffix('.lock'), 'a')
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        file.close()
        raise ValueError('Đang có một lần tìm chạy rồi. Chờ xong rồi thử lại.') from None
    return file


def busy(path):
    try:
        with open(path.with_suffix('.lock')) as file:
            fcntl.flock(file, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except FileNotFoundError:
        return False
    except BlockingIOError:
        return True
    return False


def spend(db, service):
    """Count a call before it is made, so that a failed one is counted too."""
    month = datetime.now(timezone.utc).strftime('%Y-%m')
    with db:
        db.execute('INSERT OR IGNORE INTO calls VALUES (?,?,0)', (service, month))
        if not db.execute('UPDATE calls SET count=count+1 WHERE service=? AND month=? AND count<?', (service, month, MONTHLY)).rowcount:
            raise Stop(f'Đã dùng {MONTHLY} lượt tháng này, dừng để không mất tiền.')


def find(db, keys, wanted=WANTED, maps=maps, web=web, visit=visit, say=print, pause=1):
    """Search, read every website once, save what it says. Returns the sites, the shops without one, and problems."""
    sites = dict.fromkeys(filter(None, map(own_site, SEEDS)))
    sites.update((own_site('https://'+name+'/'), None) for name, in db.execute('SELECT host FROM sites') if name not in map(host, sites))
    bare, problems, today = {}, [], datetime.now(timezone.utc).isoformat()

    def note(url):
        home = own_site(url)
        if home and host(home) not in map(host, sites):
            sites[home] = None

    if keys.get('maps'):
        try:
            for words in dict.fromkeys((*PLACES, *(f'bán sỉ cá {fish}' for fish in wanted))):
                page = None
                for _ in range(3):
                    spend(db, 'maps')
                    data = maps(words, keys['maps'], page)
                    for place in data.get('places', []):
                        if place.get('businessStatus', 'OPERATIONAL') != 'OPERATIONAL':
                            continue
                        if own_site(place.get('websiteUri') or ''):
                            note(place['websiteUri'])
                        else:
                            bare[place['id']] = dict(name=(place.get('displayName') or {}).get('text', ''), phone=place.get('nationalPhoneNumber', ''),
                                                     address=place.get('formattedAddress', ''), link=place_link(place['id']))
                    page = data.get('nextPageToken')
                    if not page:
                        break
        except Stop as error:
            problems.append(str(error))
    if keys.get('web'):
        try:
            for words in dict.fromkeys((*WEB, *(f'bán sỉ cá {fish}' for fish in wanted))):
                spend(db, 'web')
                for url in web(words, keys['web']):
                    note(url)
                time.sleep(pause)
        except Stop as error:
            problems.append(str(error))
    with db:
        for ident, place in bare.items():
            place['new'] = not db.execute('SELECT 1 FROM places WHERE id=?', (ident,)).fetchone()
            db.execute('INSERT INTO places VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET last=excluded.last', (ident, today, today))
    found = {}
    for number, home in enumerate(sites, 1):
        say(f'{number}/{len(sites)} {host(home)}')
        try:
            site = visit(home)
        except ValueError as error:
            problems.append(f'{host(home)}: {error}')
            continue
        # Two addresses may lead to one site.
        if not site or not own_site(site['url']) or host(site['url']) in found:
            continue
        name = host(site['url'])
        old = db.execute('SELECT payload FROM sites WHERE host=?', (name,)).fetchone()
        if old:
            site = kept(json.loads(old[0]), site)
        put(db, 'sites', name, site)
        site['new'] = not old
        found[name] = site
    return ranked(found.values()), list(bare.values()), problems


def kept(old, site):
    """A fresh home page, with what the inner pages said earlier."""
    site = {**{k: old[k] for k in ('goods', 'least', 'read_on', 'left') if k in old}, **site}
    if old.get('proof_url') and not site['wholesale']:
        site.update(wholesale=True, proof=old['proof'], proof_url=old['proof_url'])
    site['phones'] = list(dict.fromkeys(site['phones']+old['phones']))[:5]
    site['facebook'] = site['facebook'] or old['facebook']
    site['fish'] = [f for f in FISH if f in site['fish'] or any(g['fish'] == f for g in site.get('goods', []))]
    return site


def put(db, table, key, payload):
    now = datetime.now(timezone.utc).isoformat()
    column = {'sites': 'host', 'pages': 'url'}[table]
    with db:
        db.execute(f'INSERT INTO {table} VALUES (?,?,?,?) ON CONFLICT({column}) DO UPDATE SET payload=excluded.payload, last=excluded.last',
                   (key, json.dumps(payload, ensure_ascii=False), now, now))


def add(db, link, visit=visit):
    """Keep a link the owner found. Facebook Pages are read later, by the read command."""
    page = catalog.facebook_page(link)
    if page:
        with db:
            db.execute("INSERT OR IGNORE INTO pages VALUES (?,'{}',?,'')", (page, datetime.now(timezone.utc).isoformat()))
        return page
    home = own_site(link)
    if not home:
        raise ValueError('Cần link web của trại, hoặc link Page Facebook (không phải link bài viết hay nhóm).')
    site = visit(home)
    if not site:
        raise ValueError('Trang chủ không nói về cá cảnh.')
    old = db.execute('SELECT payload FROM sites WHERE host=?', (host(site['url']),)).fetchone()
    put(db, 'sites', host(site['url']), kept(json.loads(old[0]), site) if old else site)
    return site['url']


def study(db, only=(), deepen=deepen, facebook=catalog.facebook, say=print):
    """Read the inner pages of every saved site, then the Facebook Pages. Returns problems."""
    problems, today = [], datetime.now(timezone.utc).isoformat()
    sites = {name: json.loads(p) for name, p in db.execute('SELECT host, payload FROM sites') if not only or name in only}

    def one(name):
        try:
            return name, deepen(sites[name]['url']), ''
        except ValueError as error:
            return name, None, str(error)
    # Sites are read side by side, the pages of one site one after another.
    pool = ThreadPoolExecutor(4)
    try:
        for name, more, why in pool.map(one, sites):
            if not more:
                problems.append(f'{name}: {why}')
                continue
            site = sites[name]
            site.update(goods=more['goods'], least=more['least'], left=more['left'], read_on=today,
                        fish=[f for f in FISH if f in site['fish'] or any(g['fish'] == f for g in more['goods'])],
                        phones=list(dict.fromkeys(site['phones']+more['phones']))[:5])
            if more['proof'] and not site['wholesale']:
                site.update(wholesale=True, proof=more['proof'], proof_url=more['proof_url'])
            put(db, 'sites', name, site)
            say(f"{name}: mở {more['opened']} trang, {len(more['goods'])} món")
            if more['missed']:
                problems.append(f"{name}: {more['missed']} trang không mở được.")
    finally:
        pool.shutdown(cancel_futures=True)
    with db:
        db.executemany("INSERT OR IGNORE INTO pages VALUES (?,'{}',?,'')",
                       [(s['facebook'], today) for s in sites.values() if s['facebook']])
    mine = {s['facebook'] for s in sites.values()}
    # Pages never read come first, then the ones read longest ago.
    urls = [u for u, in db.execute('SELECT url FROM pages ORDER BY last') if not only or u in mine]
    found, why = facebook(urls)
    for url, row in found.items():
        if row.get('missing'):
            problems.append(f'{url}: không thấy nội dung.')
            continue
        put(db, 'pages', url, catalog.page_facts(row, FISH, WHOLESALE))
    say(f'Facebook: đọc {len(found)}/{len(urls)} Page')
    if why:
        problems.append(why)
    return problems


def pages_of(db):
    return {url: dict(json.loads(p), url=url, last=last) for url, p, last in db.execute('SELECT url, payload, last FROM pages')}


def ranked(sites):
    return sorted(sites, key=lambda s: (not s['wholesale'], -len(s['fish']), s['name']))


def saved(db):
    return ranked(json.loads(p) for p, in db.execute('SELECT payload FROM sites'))


def place_link(ident):
    return 'https://www.google.com/maps/search/?api=1&query='+quote('cá cảnh')+'&query_place_id='+quote(ident)


def grouped(db):
    """Suppliers, with websites and Pages of one phone number put together."""
    sites = [dict(json.loads(p), first=first) for p, first in db.execute('SELECT payload, first FROM sites')]
    pages = [dict(json.loads(p), url=url, first=first) for url, p, first in db.execute('SELECT url, payload, first FROM pages')]
    return merging.suppliers(sites, pages, tuple(FISH))


def unknown_only(bare, found):
    """Shops on Google Maps that are not one of the suppliers already found."""
    known = {phone for s in found for phone in s['phones']}
    return [place for place in bare if merging.number(place['phone']) not in known]


def dong(value):
    return f'{value:,}đ'.replace(',', '.')


def show(found, bare=(), new=(), everything=False):
    """Print suppliers. new holds the websites first met in this run."""
    for s in found:
        if s['hidden'] and not everything:
            continue
        fresh = '[MỚI] ' if s['sites'] and set(s['sites']) <= set(new) else ''
        print(f"\n{fresh}{s['name']}\n  {'Có bán sỉ' if s['wholesale'] else 'Cần hỏi có sỉ không'} | {', '.join(s['phones']) or 'chưa thấy số'}")
        if s['hidden']:
            print(f"  Đang ẩn: {s['hidden']}")
        for proof in s['proofs']:
            print(f"  Ghi: {proof['text']} ({proof['url']})")
        if s['fish']:
            print(f"  Cá: {', '.join(s['fish'])}")
        for good in s['goods']:
            price = dong(good['price']) if good['price'] else 'không ghi giá'
            if good['top']:
                price += ' - '+dong(good['top'])
            print(f"    {good['fish']}: {good['name']} | {price}{' | hết hàng' if good['stock'] is False else ''} | {good['url']}")
        if s['left']:
            print(f"    (còn {s['left']} trang cá chưa mở, xem thêm trên web)")
        if s['least']:
            print(f"  Số lượng tối thiểu, web ghi: {s['least']}")
        for site in s['sites']:
            print(f'  Web: {site}')
        for page in s['pages']:
            print(f"  Page: {page['url']}{'' if page['name'] else ' (chưa đọc)'}")
        if s['last_post']:
            print(f"  Bài gần nhất thấy được: {s['last_post'][:10]}")
    hidden = [s for s in found if s['hidden']]
    if hidden and not everything:
        print(f"\nĐang ẩn {len(hidden)} mối: "+'; '.join(f"{s['name']} ({s['hidden']})" for s in hidden)+'. Xem đủ: list --all')
    if bare:
        print('\nChỉ có trên Google Maps (không lưu lại tên và số, anh chép nếu cần):')
        for place in bare:
            print(f"- {'[MỚI] ' if place['new'] else ''}{place['name']} | {place['phone'] or 'không có số'} | {place['address']}\n  {place['link']}")


def key_file(root):
    return root/'.aquaintel/suppliers.json'


def keys_of(root):
    try:
        stored = json.loads(key_file(root).read_text('utf8'))
    except FileNotFoundError:
        stored = {}
    return {name: os.getenv(variable) or stored.get(name, '') for name, variable in KEYS.items()}


def save_key(root, name, value):
    if not re.fullmatch(r'[\w-]{20,200}', value):
        raise ValueError('Khóa không đúng dạng.')
    path = key_file(root)
    try:
        stored = json.loads(path.read_text('utf8'))
    except FileNotFoundError:
        stored = {}
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_suffix('.tmp')
    with os.fdopen(os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as file:
        json.dump({**stored, name: value}, file)
    draft.replace(path)


def main(argv=None, root=ROOT):
    os.umask(0o077)
    cli = argparse.ArgumentParser(prog='python -m aquaintel.suppliers')
    commands = cli.add_subparsers(dest='cmd', required=True)
    commands.add_parser('key').add_argument('name', choices=KEYS)
    search = commands.add_parser('find')
    search.add_argument('--try', dest='trial', action='store_true', help='Không lưu')
    search.add_argument('--fish', help='Các loại cá, ngăn bằng dấu phẩy')
    inner = commands.add_parser('read')
    inner.add_argument('hosts', nargs='*', help='Chỉ đọc các web này, ví dụ chautongfishfarm.com')
    inner.add_argument('--try', dest='trial', action='store_true', help='Đọc các web có sẵn, không lưu')
    commands.add_parser('add').add_argument('link')
    commands.add_parser('list').add_argument('--all', action='store_true', help='Cả mối đang ẩn')
    args = cli.parse_args(argv)
    try:
        if args.cmd == 'key':
            save_key(root, args.name, getpass.getpass('Dán khóa rồi Enter (không hiện chữ): ').strip())
            print('Đã lưu khóa trên máy này.')
            return 0
        if (root/'.aquaintel/mini.json').is_file() and not getattr(args, 'trial', False):
            raise ValueError('Máy này chỉ là máy con, dữ liệu nằm ở Mac mini. Chạy lệnh trên Mac mini, hoặc thêm --try sau find hay read để thử mà không lưu.')
        path = root/'data/suppliers.sqlite'
        if args.cmd == 'add':
            with closing(opened(path)) as db:
                print('Đã lưu', add(db, args.link))
            return 0
        if args.cmd == 'read':
            if not args.trial and not path.is_file():
                raise ValueError('Chưa có mối nào. Chạy find hoặc add trước.')
            with nullcontext() if args.trial else turn(path), closing(opened(':memory:' if args.trial else path)) as db:
                early = find(db, {})[2] if args.trial else []
                only = {host('https://'+h.removeprefix('https://')) for h in args.hosts}
                unknown = only-{name for name, in db.execute('SELECT host FROM sites')}
                if unknown:
                    raise ValueError('Chưa có web: '+', '.join(sorted(unknown)))
                problems = early+study(db, only)
                show([s for s in grouped(db) if not only or only & set(map(host, s['sites']))], everything=bool(only))
            for problem in problems:
                print('! '+problem, file=sys.stderr)
            print('\nGiá là giá niêm yết trên web, không phải giá sỉ.')
            return 0
        if args.cmd == 'list':
            if not path.is_file():
                raise ValueError('Chưa tìm lần nào.')
            with closing(opened(path)) as db:
                show(grouped(db), everything=args.all)
            return 0
        keys = keys_of(root)
        if args.trial and any(keys.values()):
            print('Lưu ý: chạy thử không đếm vào hạn mức tháng.')
        for name, title in (('maps', 'Google Maps'), ('web', 'tìm web')):
            if not keys[name]:
                print(f'Chưa có khóa {title}, bỏ qua phần này. Thêm bằng: python -m aquaintel.suppliers key {name}')
        wanted = tuple(filter(None, (f.strip() for f in args.fish.split(',')))) if args.fish else WANTED
        if len(wanted) > 15:
            raise ValueError('Tối đa 15 loại cá mỗi lần.')
        with nullcontext() if args.trial else turn(path), closing(opened(':memory:' if args.trial else path)) as db:
            sites, bare, problems = find(db, keys, wanted)
            found = grouped(db)
        bare = unknown_only(bare, found)
        show(found, bare, [s['url'] for s in sites if s['new']])
        for problem in problems:
            print('! '+problem, file=sys.stderr)
        shown = [s for s in found if not s['hidden']]
        print(f"\n{len(shown)} mối, {sum(s['wholesale'] for s in shown)} mối ghi có bán sỉ, {len(bare)} nơi chỉ có trên Google Maps.")
        return 0
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, sqlite3.Error) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
