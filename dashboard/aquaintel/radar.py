"""Public purchase-intent review queue, independent from Facebook archives."""
import hashlib
import html
import xml.etree.ElementTree as ET
import json
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

from .demand import catalog
from .prices import fold

DEFAULT = 'Hồng mi bóng đêm | Fila, Cá Congo | Congo, Cá cầu vồng | Rainbowfish'
STATUSES = ('new', 'reviewed', 'contacted', 'converted', 'dismissed')
RULES = (
    ('Tìm mua', 95, r'\b(?:can mua|tim mua|muon mua|can tim|dang tim|ai (?:ban|co ban)|mua o dau|mua cho nao|cho nao ban|o dau ban|shop nao ban|mua dau|xin dia chi mua)\b'),
    ('Muốn lấy', 90, r'\b(?:chot|lay cho (?:em|minh|anh)|(?:em|minh|anh) lay|muon dat|dat mua)\b'),
    ('Hỏi tồn kho', 75, r'\b(?:con hang|con ca|co san khong|con (?:ko|khong|k)|het chua)\b'),
    ('Hỏi giá', 65, r'\b(?:xin gia|bao nhieu|gia (?:bao nhieu|sao|bn|nhieu|the nao)|gia\s*\?|ib gia|inbox gia|how much)\b'),
    ('Hỏi nơi bán / giao hàng', 60, r'\b(?:xin dia chi|shop o dau|dia chi shop|co ship|ship .{0,35}(?:ko|khong|k|dc|duoc)|phi ship)\b'),
    ('Cần tư vấn chọn cá', 45, r'\b(?:nen (?:nuoi|tha) ca gi|tu van (?:chon |tha |nuoi )?ca|moi setup ho|moi lam ho|moi choi thuy sinh)\b'),
)
SELL = re.compile(r'\b(?:can ban|thanh ly|xa hang|ban si|moi ve hang|hang moi ve|pass ca|shop em co|gia ban|chuyen ban|da mua|da chot|da tim duoc|da ban|khong mua|khong can mua|khong lay|het hang|khong con hang)\b')
GEAR = re.compile(r'\b(?:may loc|den led|thuc an|cam ca|phu kien|ho kinh|be kinh|thuoc ca|phan nen)\b')


def now():
    return datetime.now(timezone.utc)


def classify(text, keywords, context=''):
    names = catalog(keywords)
    normalized = fold(text)
    if SELL.search(normalized) or GEAR.search(normalized):
        return None

    def matched(value):
        return sorted({name for alias, name in names.items()
                       if re.search(r'(?<!\w)' + re.escape(alias) + r'(?!\w)', fold(value))})

    fish = matched(text)
    rule = next(((label, score) for label, score, pattern in RULES
                 if re.search(pattern, normalized)), None)
    if not rule:
        return None
    inferred = False
    if not fish:
        parent = matched(context)
        if len(parent) == 1 and not GEAR.search(fold(context)):
            fish, inferred = parent, True
        elif rule[0] != 'Cần tư vấn chọn cá' or not re.search(r'\b(?:ca|thuy sinh)\b', normalized):
            return None
    if not fish and rule[0] != 'Cần tư vấn chọn cá':
        return None
    label, score = rule
    if inferred:
        score -= 15
    product = ', '.join(fish) or 'Chưa xác định'
    draft = ('Anh/chị đang tìm cá cho hồ kích thước bao nhiêu và ngân sách khoảng bao nhiêu ạ?'
             if not fish else f'Anh/chị đang quan tâm {product}, cho em hỏi size và số lượng mình cần để em kiểm tra hàng và báo giá nhé.')
    return dict(intent=label, score=score, product=product,
                inferred=inferred, draft=draft)


def source_url(value):
    url = urlsplit(value)
    if url.scheme != 'https' or not url.hostname or url.username or url.password or len(value) > 1800:
        raise ValueError('Nhập link HTTPS của nội dung gốc.')
    host = url.hostname.lower()
    if host == 'facebook.com' or host.endswith('.facebook.com') or host == 'fb.watch':
        raise ValueError('Radar này dành cho nguồn ngoài Facebook.')
    if host == 'youtu.be' or host == 'youtube.com' or host.endswith('.youtube.com'):
        source = 'YouTube'
    elif host == 'tiktok.com' or host.endswith('.tiktok.com'):
        source = 'TikTok'
    elif host == 'instagram.com' or host.endswith('.instagram.com'):
        source = 'Instagram'
    else:
        source = 'Web / Diễn đàn'
    return source


def lead(url, text, keywords, context='', published='', key=None, automated=False):
    text = text.strip()
    if not 1 <= len(text) <= 4000:
        raise ValueError('Nội dung phải từ 1 đến 4.000 ký tự.')
    source = source_url(url)
    result = classify(text, keywords, context)
    if not result:
        return None
    # Reduce collection of contact information in retained excerpts.
    text = re.sub(r'\b[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b', '[email đã ẩn]', text)
    text = re.sub(r'(?<!\d)(?:\+?84|0)(?:[ .-]?\d){9}(?!\d)', '[số điện thoại đã ẩn]', text)
    ident = hashlib.sha256((key or url+'\n'+fold(text)).encode()).hexdigest()[:32]
    return dict(result, id=ident, source=source, url=url, text=text,
                published=published, observed=now().isoformat(), automated=automated)


def request_youtube(resource, params, key):
    endpoint = 'https://www.googleapis.com/youtube/v3/' + resource
    request = Request(endpoint+'?'+urlencode(dict(params, key=key)),
                      headers={'Accept': 'application/json'})
    try:
        with urlopen(request, timeout=12) as response:
            return json.load(response)
    except HTTPError as exc:
        try:
            reason = json.load(exc)['error']['errors'][0]['reason']
        except (KeyError, IndexError, ValueError, TypeError):
            reason = 'HTTP '+str(exc.code)
        # Never put the request URL or API key into the UI.
        raise ValueError('YouTube: '+re.sub(r'[^a-zA-Z0-9 _-]', '', str(reason))[:80]) from None
    except (URLError, TimeoutError):
        raise ValueError('Không kết nối được YouTube. Kiểm tra mạng.') from None


def scan_youtube(keywords, key, fetch=request_youtube):
    if not key:
        raise ValueError('Cần YouTube Data API key để quét tự động.')
    names = list(dict.fromkeys(catalog(keywords).values()))
    if not 1 <= len(names) <= 5:
        raise ValueError('Quét từ 1 đến 5 dòng cá mỗi lượt.')
    seen, hits, warnings = set(), {}, []
    stats = dict(videos=0, comments=0, matched=0, warnings=warnings)
    cutoff = now()-timedelta(days=90)
    for name in names:
        search = fetch('search', dict(part='snippet', type='video', q=name if fold(name).startswith("ca ") else "cá "+name,
            maxResults=4, relevanceLanguage='vi', regionCode='VN', order='relevance',
            publishedAfter=cutoff.isoformat()), key)
        for item in search.get('items', []):
            vid = item.get('id', {}).get('videoId', '')
            if not re.fullmatch(r'[A-Za-z0-9_-]{11}', vid) or vid in seen:
                continue
            seen.add(vid)
            context = item.get('snippet', {}).get('title', '')
            try:
                data = fetch('commentThreads', dict(part='snippet', videoId=vid,
                    order='time', textFormat='plainText', maxResults=50), key)
            except ValueError as exc:
                if 'commentsDisabled' in str(exc) or 'videoNotFound' in str(exc):
                    warnings.append(str(exc))
                    continue
                raise
            stats['videos'] += 1
            for thread in data.get('items', []):
                comment = thread.get('snippet', {}).get('topLevelComment', {})
                cid = comment.get('id', '')
                if not re.fullmatch(r'[A-Za-z0-9_.-]{1,200}', cid):
                    continue
                snippet = comment.get('snippet', {})
                stats['comments'] += 1
                row = lead('https://www.youtube.com/watch?'+urlencode({'v':vid,'lc':cid}),
                           (snippet.get('textOriginal') or snippet.get('textDisplay') or ' ')[:4000],
                           keywords, context, snippet.get('publishedAt',''), 'yt:'+cid, True) if (snippet.get('textOriginal') or snippet.get('textDisplay') or '').strip() else None
                if row:
                    hits[row['id']] = row
    stats['matched'] = len(hits)
    return list(hits.values()), stats


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_alerts(url):
    parts = urlsplit(url)
    if (parts.scheme != 'https' or parts.netloc != 'www.google.com'
            or not re.fullmatch(r'/alerts/feeds/[0-9]+/[0-9]+/?', parts.path)
            or parts.query or parts.fragment):
        raise ValueError('Dán đúng link RSS dạng https://www.google.com/alerts/feeds/… từ Google Alerts.')
    try:
        with build_opener(NoRedirect()).open(Request(url), timeout=15) as response:
            raw = response.read(1_000_001)
    except (HTTPError, URLError, TimeoutError):
        raise ValueError('Không đọc được Google Alerts RSS. Kiểm tra link và mạng.') from None
    if len(raw) > 1_000_000:
        raise ValueError('Feed quá lớn.')
    return raw


def scan_alerts(keywords, url, fetch=request_alerts):
    try:
        root = ET.fromstring(fetch(url))
    except ET.ParseError:
        raise ValueError('Feed không phải XML hợp lệ.') from None
    def clean(text):
        return html.unescape(re.sub(r'<[^>]+>', '', text or '')).strip()
    ns = {'a':'http://www.w3.org/2005/Atom'}
    entries = root.findall('a:entry', ns)
    hits = {}
    for entry in entries[:100]:
        link = entry.find('a:link', ns)
        href = link.get('href','') if link is not None else ''
        parts = urlsplit(href)
        if parts.hostname in ('www.google.com','google.com') and parts.path=='/url':
            href = parse_qs(parts.query).get('url',[''])[0]
        title = clean(entry.findtext('a:title','',ns))
        content = clean(entry.findtext('a:content','',ns))
        published = entry.findtext('a:published','',ns)
        excerpt = (title+'\n'+content).strip()[:4000]
        if not href or not excerpt:
            continue
        try:
            row = lead(href, excerpt, keywords, published=published, automated=True)
        except ValueError:
            continue
        if row:
            row['via'] = 'Google Alerts'
            hits[row['id']] = row
    return list(hits.values()), dict(entries=min(100,len(entries)), matched=len(hits), warnings=[])


def radar(path, body):
    action = body.get('action', 'list')
    if action in ('scan','alerts'):
        if os.getenv('CODEX_SANDBOX_NETWORK_DISABLED') == '1':
            raise ValueError('Phiên này không có mạng. Chạy AquaIntel trên Mac để quét.')
    if action == 'alerts':
        rows, stats = scan_alerts(body.get('keywords', DEFAULT), body['feed'])
    elif action == 'scan':
        rows, stats = scan_youtube(body.get('keywords', DEFAULT), body.get('key') or os.getenv('YOUTUBE_API_KEY',''))
    elif action == 'add':
        row = lead(body['url'], body['text'], body.get('keywords', DEFAULT), body.get('context',''))
        if not row:
            raise ValueError('Chưa thấy tín hiệu mua phù hợp. Kiểm tra từ khóa và nội dung gốc.')
        rows, stats = [row], None
    else:
        rows, stats = [], None
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS radar (id TEXT PRIMARY KEY, payload TEXT NOT NULL, status TEXT NOT NULL, note TEXT NOT NULL, expiry TEXT)')
        db.execute('DELETE FROM radar WHERE expiry IS NOT NULL AND expiry <= ?', (now().isoformat(),))
        for row in rows:
            expiry = (now()+timedelta(days=28)).isoformat() if row['automated'] else None
            db.execute("""INSERT INTO radar VALUES (?, ?, 'new', '', ?)
                       ON CONFLICT(id) DO UPDATE SET payload=excluded.payload, expiry=excluded.expiry""",
                       (row['id'], json.dumps(row, ensure_ascii=False), expiry))
        if action == 'update':
            status, note = body['status'], body.get('note','')
            if status not in STATUSES or not isinstance(note,str) or len(note)>500:
                raise ValueError('Trạng thái hoặc ghi chú không hợp lệ.')
            if not db.execute('UPDATE radar SET status=?, note=? WHERE id=?',
                              (status,note,body['id'])).rowcount:
                raise ValueError('Tín hiệu không còn trong danh sách.')
        elif action == 'delete':
            db.execute('DELETE FROM radar WHERE id=?', (body['id'],))
        elif action not in ('list','scan','alerts','add'):
            raise ValueError('Lệnh Radar không hợp lệ.')
        result = [dict(json.loads(payload), status=status, note=note)
                  for payload,status,note in db.execute('SELECT payload,status,note FROM radar')]
    result.sort(key=lambda r: (r['score'],r['published'] or r['observed']), reverse=True)
    return {'rows':result,'scan':stats,'configured':bool(os.getenv('YOUTUBE_API_KEY'))}
