"""AquaIntel peer protocol. Only trusted Macs under the same user's SSH account."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shlex
import sqlite3
import subprocess
import sys
import threading
import time
import uuid

from . import favorites, shared
from .classification import ClassificationStore
from .ledger import ledger
from .radar import radar

ROOT = Path(__file__).resolve().parents[1]
VERSION = 1
COLUMNS = 'day,kind,category,name,milli,unit,price,total,note,removed'


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return sha256(encode(value).encode()).hexdigest() if value is not None else None


def connection(root):
    root.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root/'sync.sqlite', timeout=15)
    db.execute('CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS mirrors (key TEXT PRIMARY KEY, stamp INTEGER, payload TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS hidden (id TEXT PRIMARY KEY)')
    db.execute('CREATE TABLE IF NOT EXISTS baseline (key TEXT PRIMARY KEY, hash TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS conflicts (key TEXT PRIMARY KEY, local TEXT, remote TEXT)')
    db.execute("INSERT OR IGNORE INTO settings VALUES ('device',?)", (encode(uuid.uuid4().hex),))
    db.commit()
    return db


def settings(db):
    return {k: json.loads(v) for k,v in db.execute('SELECT name,value FROM settings')}


def put(db, **values):
    db.executemany('INSERT OR REPLACE INTO settings VALUES (?,?)', [(k,encode(v)) for k,v in values.items()])


def stamp(root):
    path = root/"sync.sqlite"
    return str(path.stat().st_mtime_ns) if path.exists() else ""


def remote_index(root):
    if not (root/'sync.sqlite').exists():
        return {}, set()
    with closing(sqlite3.connect((root/'sync.sqlite').as_uri()+'?mode=ro', uri=True)) as db:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'mirrors','hidden'} <= tables:
            return {}, set()
        return dict(db.execute('SELECT key,stamp FROM mirrors')), {r[0] for r in db.execute('SELECT id FROM hidden')}


def remote_rows(root, key):
    with closing(sqlite3.connect((root/'sync.sqlite').as_uri()+'?mode=ro', uri=True)) as db:
        result = db.execute('SELECT payload FROM mirrors WHERE key=?', (key,)).fetchone()
        if not result:
            raise ValueError('Không tìm thấy lượt đồng bộ.')
        return json.loads(result[0])


@contextmanager
def transaction(root):
    stores = [('cashbook','cash'),('classification','labels_db'),('radar','leads')]
    with closing(connection(root)) as db, db:
        cfg = settings(db)
        if not cfg.get('initialized'):
            # Only create absent schemas on first use. A replaced database must
            # not be interpreted as a deletion of every previously shared row.
            ledger(root/'cashbook.sqlite', {'action':'list'})
            radar(root/'radar.sqlite', {'action':'list'})
            ClassificationStore(root/'classification.sqlite').connect().close()
        for name,_ in shared.STORES:
            if not cfg.get('more') and not (root/(name+'.sqlite')).is_file():
                shared.create(root, name)
        for name,alias in (*stores,*shared.STORES):
            path = root/(name+'.sqlite')
            if not path.is_file():
                raise ValueError(f'Thiếu {name}.sqlite. Dừng đồng bộ để bảo vệ dữ liệu.')
            db.execute(f'ATTACH DATABASE ? AS {alias}', (str(path),))
        db.execute('BEGIN IMMEDIATE')
        cfg = settings(db)
        for name,alias in (*stores,*shared.STORES):
            known = cfg.get('more' if (name,alias) in shared.STORES else 'initialized')
            db.execute(f'CREATE TABLE IF NOT EXISTS {alias}.sync_owner (device TEXT PRIMARY KEY)')
            owner = db.execute(f'SELECT device FROM {alias}.sync_owner').fetchone()
            if owner != (cfg['device'],):
                if owner or known:
                    raise ValueError(f'{name}.sqlite đã bị thay thế hoặc thuộc máy khác. Dừng đồng bộ.')
                db.execute(f'INSERT INTO {alias}.sync_owner VALUES (?)',(cfg['device'],))
        if not cfg.get('initialized') or not cfg.get('more'):
            put(db,initialized=True,more=True)
        shared.prepare(db)
        db.execute('CREATE TABLE IF NOT EXISTS cash.sync_ids (id INTEGER PRIMARY KEY, uid TEXT UNIQUE)')
        db.execute('''INSERT INTO cash.sync_ids SELECT id,lower(hex(randomblob(16))) FROM cash.entries
                      WHERE id NOT IN (SELECT id FROM cash.sync_ids)''')
        yield db


def snapshot(db, root):
    from .ui import archives, archive_rows
    device = settings(db)['device']
    data = {}
    for key, folder in archives(root).items():
        path = folder/'posts.json'
        stamp = path.stat().st_mtime_ns
        rows = archive_rows(folder, root)
        if stamp != path.stat().st_mtime_ns:
            raise ValueError('Lượt thu thập đang thay đổi. Thử đồng bộ lại.')
        name = 'mirror/'+device+'/'+sha256(key.encode()).hexdigest()
        data[name] = [stamp,rows]
    for key,stamp,payload in db.execute('SELECT * FROM mirrors'):
        data[key] = [stamp,json.loads(payload)]
    hidden = root/'aggregate_excluded.json'
    ids = set(json.loads(hidden.read_text())) if hidden.exists() else set()
    ids.update(r[0] for r in db.execute('SELECT id FROM hidden'))
    db.executemany('INSERT OR IGNORE INTO hidden VALUES (?)', [(str(pid),) for pid in ids])
    data.update({'hide/'+str(pid):True for pid in ids})
    for uid,*values in db.execute(f'SELECT uid,{COLUMNS} FROM cash.entries JOIN cash.sync_ids USING(id)'):
        data['cash/'+uid] = values
    for pid,h,v,m,p in db.execute("SELECT * FROM labels_db.labels WHERE method IN ('manual','ai')"):
        data['label/'+encode([pid,h])] = [v,m,json.loads(p)]
    for rid,p,status,note,expiry in db.execute('SELECT * FROM leads.radar'):
        data['radar/'+rid] = [json.loads(p),status,note,expiry]
    data.update(shared.collect(db, root))
    return data


def without_more(values):
    return {k:v for k,v in values.items() if not k.startswith(shared.KINDS)}


def check_loves(root, base):
    # A lost file is not a request to unstar everything on the other Macs.
    if not (root/'favorites.json').exists() and any(v is not None and k.startswith('love/') for k,v in base.items()):
        raise ValueError('Thiếu favorites.json. Dừng đồng bộ để bảo vệ dữ liệu.')


def apply(db, key, value, root):
    kind, _, ident = key.partition('/')
    if kind == 'mirror':
        if not re.fullmatch(r'[a-f0-9]{32}/[a-f0-9]{64}', ident) or ident.startswith(settings(db)['device']+'/'):
            raise ValueError('Sai nguồn bản lưu.')
        stamp, rows = value
        db.execute('INSERT OR REPLACE INTO mirrors VALUES (?,?,?)', (key,stamp,encode(rows)))
    elif kind == 'hide' and value is True:
        db.execute('INSERT OR IGNORE INTO hidden VALUES (?)', (ident,))
    elif kind == 'cash' and value is not None:
        row = db.execute('SELECT id FROM cash.sync_ids WHERE uid=?', (ident,)).fetchone()
        if row:
            db.execute(f'UPDATE cash.entries SET ({COLUMNS})=(?,?,?,?,?,?,?,?,?,?),revision=revision+1 WHERE id=?',
                       (*value,row[0]))
        else:
            created = db.execute(f'INSERT INTO cash.entries({COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?)', value)
            db.execute('INSERT INTO cash.sync_ids VALUES (?,?)', (created.lastrowid,ident))
    elif kind == 'label':
        pid,h = json.loads(ident)
        if value is None:
            db.execute('DELETE FROM labels_db.labels WHERE post_id=? AND content_hash=?', (pid,h))
        else:
            version,method,label = value
            if method not in ('manual','ai'):
                raise ValueError('Sai loại nhãn.')
            db.execute('INSERT OR REPLACE INTO labels_db.labels VALUES (?,?,?,?,?)',
                       (pid,h,version,method,encode(label)))
    elif kind == 'radar':
        if value is None:
            db.execute('DELETE FROM leads.radar WHERE id=?', (ident,))
        else:
            payload,status,note,expiry = value
            db.execute('INSERT OR REPLACE INTO leads.radar VALUES (?,?,?,?,?)',
                       (ident,encode(payload),status,note,expiry))
    else:
        shared.apply(db, root, key, value)


def exchange(root, request):
    if request.get('version') != VERSION:
        raise ValueError('Hai máy cần dùng cùng phiên bản đồng bộ.')
    with closing(connection(root)) as db:
        cfg = settings(db)
    if cfg.get('role') != 'hub':
        raise ValueError('Chưa bật chế độ trung tâm trên Mac mini.')
    result = dict(version=VERSION, hub=cfg['device'], more=True)
    if request.get('probe'):
        return result
    peer = request['device']
    if request['hub'] != cfg['device'] or peer == cfg['device'] or not re.fullmatch('[a-f0-9]{32}',peer):
        raise ValueError('Sai mã máy trung tâm hoặc trùng mã thiết bị.')
    base, changes = request['base'], request['changes']
    with transaction(root) as db:
        if settings(db).get('role') != 'hub':
            raise ValueError('Đã tắt trung tâm.')
        data = snapshot(db, root)
        if not request.get('more'):
            data, base, changes = map(without_more, (data, base, changes))
        check_loves(root, base)
        accepted = set()
        for key,value in changes.items():
            if key.startswith('mirror/') and not key.startswith('mirror/'+peer+'/'):
                raise ValueError('Không được sửa lượt của máy khác.')
            # Only one device owns each collection. It may have collected
            # more rows since a previous upload whose reply was lost.
            if key.startswith('mirror/') and key in data and data[key][0] > value[0]:
                raise ValueError('Bản lưu trên máy nguồn cũ hơn bản đã đồng bộ.')
            if key.startswith('mirror/') or digest(data.get(key)) == base.get(key):
                apply(db,key,value,root)
                data[key] = value
                accepted.add(key)
        shared.listener.settle(db, 'ears.')
        # A missing archive file is not an explicit deletion. Only a new
        # snapshot from its original owner can change a mirrored archive.
        for key in base.keys() - data.keys():
            if key.startswith(('mirror/','hide/','cash/')) and base[key] is not None:
                raise ValueError('Thiếu dữ liệu trên Mac mini. Kiểm tra bản lưu trước khi đồng bộ lại.')
        # Include rejected writes even when the server's current value is absent.
        delta = {k:data.get(k) for k in data.keys() | base.keys() | changes.keys()
                 if k not in accepted and (k in changes or digest(data.get(k)) != base.get(k))}
        put(db, last_peer=time.time(), paired_role='hub')
        return dict(result, accepted=list(accepted), delta=delta)


def replicate(root, send):
    with transaction(root) as db:
        cfg = settings(db)
        if cfg.get('role') != 'client':
            raise ValueError('Chưa cấu hình máy con.')
        base = dict(db.execute('SELECT key,hash FROM baseline'))
        check_loves(root, base)
        local = snapshot(db, root)
        changes = {k:local.get(k) for k in local.keys() | base.keys()
                   if digest(local.get(k)) != base.get(k)
                   and (not k.startswith('mirror/') or k.startswith('mirror/'+cfg['device']+'/'))
                   and (k in local or k.startswith(('label/','radar/',*shared.DELETABLE)))}
    # Never hold database locks during network I/O.
    hello = send(dict(version=VERSION,probe=True))
    if hello['version'] != VERSION or hello['hub'] == cfg['device'] or cfg.get('hub',hello['hub']) != hello['hub']:
        raise ValueError('Mã Mac mini đã thay đổi hoặc trùng máy này. Đã dừng đồng bộ.')
    with closing(connection(root)) as db, db:
        put(db,hub=hello['hub'],paired_role='client')
    if not hello.get('more'):
        base, changes = without_more(base), without_more(changes)
    result = send(dict(version=VERSION,hub=hello['hub'],device=cfg['device'],base=base,changes=changes,more=True))
    if result['hub'] != hello['hub'] or result['version'] != VERSION:
        raise ValueError('Phản hồi từ sai trung tâm.')
    with transaction(root) as db:
        current = snapshot(db, root)
        received = 0
        for key, in db.execute('SELECT key FROM conflicts').fetchall():
            if key not in result['delta'] and key not in changes:
                db.execute('DELETE FROM conflicts WHERE key=?',(key,))
        for key in result['accepted']:
            db.execute('INSERT OR REPLACE INTO baseline VALUES (?,?)',(key,digest(changes[key])))
            db.execute('DELETE FROM conflicts WHERE key=?',(key,))
        for key,value in result['delta'].items():
            here = current.get(key)
            if key.startswith('mirror/'+cfg['device']+'/') and here != value:
                raise ValueError('Kiểm tra bản lưu gốc trên máy này trước khi đồng bộ lại.')
            if here != value:
                agreed = value
                if digest(here) != base.get(key):
                    # When this Mac's version wins, the next sync sends it to the hub.
                    agreed = shared.merge(key, here, value)
                if agreed is ...:
                    db.execute('INSERT OR REPLACE INTO conflicts VALUES (?,?,?)',(key,encode(here),encode(value)))
                    continue
                if agreed != here:
                    apply(db,key,agreed,root)
                    received += 1
            db.execute('INSERT OR REPLACE INTO baseline VALUES (?,?)',(key,digest(value)))
            db.execute('DELETE FROM conflicts WHERE key=?',(key,))
        shared.listener.settle(db, 'ears.')
        put(db, last=time.time(), sent=len(result['accepted']), received=received, error='')


def resolve(root, key, choice, token):
    with transaction(root) as db:
        row = db.execute('SELECT local,remote FROM conflicts WHERE key=?',(key,)).fetchone()
        if not row or digest(row) != token or snapshot(db, root).get(key) != json.loads(row[0]):
            raise ValueError('Dữ liệu đã thay đổi. Đồng bộ lại trước khi chọn.')
        remote = json.loads(row[1])
        if choice == 'remote':
            apply(db,key,remote,root)
        elif choice != 'local':
            raise ValueError('Chọn phiên bản cần giữ.')
        db.execute('INSERT OR REPLACE INTO baseline VALUES (?,?)',(key,digest(remote)))
        db.execute('DELETE FROM conflicts WHERE key=?',(key,))


def ssh_request(config, payload):
    command = 'cd ' + shlex.quote(config['path']) + ' && exec .venv/bin/python -m aquaintel.sync --serve'
    args = ['/usr/bin/ssh','-T','-oBatchMode=yes','-oStrictHostKeyChecking=yes',
            '-oConnectTimeout=8','-oClearAllForwardings=yes','-oForwardAgent=no',
            '-oForwardX11=no','--',config['host'],command]
    try:
        proc = subprocess.run(args,input=encode(payload).encode(),capture_output=True,timeout=120)
    except subprocess.TimeoutExpired:
        raise ValueError('Mac mini phản hồi quá lâu. Kiểm tra mạng rồi thử lại.') from None
    if proc.returncode:
        raise ValueError('Không kết nối được. Kiểm tra SSH, khóa máy chủ, đường dẫn và .venv trên Mac mini.')
    try:
        response = json.loads(proc.stdout)
    except ValueError:
        raise ValueError('Phản hồi SSH không hợp lệ. Kiểm tra phiên bản AquaIntel trên Mac mini.') from None
    if 'error' in response:
        raise ValueError(response['error'])
    return response


def configure(root, body):
    role = body['role']
    if role not in ('off','hub','client'):
        raise ValueError('Chọn vai trò cho máy.')
    with closing(connection(root)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        cfg = settings(db)
        if role != 'off' and cfg.get('paired_role',role) != role:
            raise ValueError('Máy đã ghép nối. Giữ nguyên vai trò để tránh trộn dữ liệu.')
        if role == 'client':
            paired = body.get('transport') == 'paired'
            if paired and not (root.parent/'.aquaintel'/'bridge'/'client'/'key.pem').is_file():
                raise ValueError('Máy chưa có bộ ghép nối tự động.')
            if paired:
                body = dict(body,host='auto',path='/')
            if not all(isinstance(body.get(k),str) for k in ('host','path')):
                raise ValueError('Thiếu địa chỉ SSH hoặc đường dẫn.')
            host,path,minutes = body['host'].strip(),body['path'].strip(),body['minutes']
            if not re.fullmatch(r'(?:[a-zA-Z0-9_][\w.-]*@)?[a-zA-Z0-9][a-zA-Z0-9_.-]*',host):
                raise ValueError('Nhập user@mac-mini.local hoặc tên máy trong cấu hình SSH.')
            if not path.startswith('/') or any(ord(c)<32 for c in path):
                raise ValueError('Nhập đường dẫn tuyệt đối tới thư mục dashboard trên Mac mini.')
            if type(minutes) is not int or not 0 <= minutes <= 1440:
                raise ValueError('Chọn 0–1440 phút.')
            put(db,host=host,path=path,minutes=minutes,transport='paired' if paired else 'ssh')
        put(db,role=role,error='',attempt=time.time())


def status(root):
    with closing(connection(root)) as db:
        cfg = settings(db)
        cfg.setdefault('role','off')
        cfg['folder'] = str(root.parent)
        cfg['conflicts'] = [dict(key=k,local=json.loads(a),remote=json.loads(b),token=digest((a,b)))
                            for k,a,b in db.execute('SELECT * FROM conflicts')]
        return cfg


class Service:
    def __init__(self, root):
        self.root = root
        self.lock = threading.Lock()

    def handle(self, body):
        action = body.get('action','status')
        if action == 'status':
            return dict(status(self.root),busy=self.lock.locked())
        if not self.lock.acquire(blocking=False):
            raise ValueError('Đang đồng bộ. Vui lòng chờ.')
        try:
            if action == 'save':
                configure(self.root,body)
            elif action == 'resolve':
                resolve(self.root,body['key'],body['choice'],body['token'])
            elif action in ('run','auto'):
                cfg = status(self.root)
                if action == 'auto' and (cfg['role'] != 'client' or not cfg.get('minutes')
                        or time.time() < cfg.get('attempt',0)+cfg['minutes']*60):
                    return
                try:
                    if cfg.get('transport')=='paired':
                        from .bridge import client
                        client(self.root)
                    else:
                        replicate(self.root,lambda request:ssh_request(cfg,request))
                except Exception as exc:
                    with closing(connection(self.root)) as db, db:
                        put(db,error=str(exc) if isinstance(exc,ValueError) else 'Đồng bộ lỗi. Kiểm tra dữ liệu và kết nối.')
                finally:
                    with closing(connection(self.root)) as db, db:
                        put(db,attempt=time.time())
            else:
                raise ValueError('Thao tác không hợp lệ.')
            return status(self.root)
        finally:
            self.lock.release()

    def loop(self):
        while True:
            time.sleep(15)
            try:
                if (self.root/'sync.sqlite').exists():
                    self.handle({'action':'auto'})
            except (ValueError,OSError,sqlite3.Error):
                continue


if __name__ == '__main__' and sys.argv[1:] == ['--serve']:
    os.umask(0o077)
    try:
        output = exchange(ROOT/'data', json.load(sys.stdin))
    except (ValueError,KeyError,TypeError,sqlite3.Error,OSError) as exc:
        output = dict(error=str(exc))
    print(encode(output))
