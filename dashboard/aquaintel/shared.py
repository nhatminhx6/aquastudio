"""Everything beyond posts, labels, radar and the cash book that Macs keep the same.

sync.py attaches the databases below, so one transaction covers them all. The Page
token, Page messages and the running scan stay on the Mac that uses them.
"""
import json
import re

from . import favorites, leads, listener, native, seek
from .video import video

STORES = (('listener','ears'), ('seek','hunt'), ('leads','pairs'), ('video','clips'), ('fanpage','shop'))
# Old apps stop on records they do not know, so these travel only between two updated Macs.
KINDS = ('love/','name/','rule/','heard/','want/','mark/','deal/','video/','product/','shop/')
DELETABLE = ('love/','rule/','want/','product/','shop/')
PRODUCT = 'name,aliases,size,price,unit,stock,note'
PROJECT = 'name,data,updated,removed'
SHOP = ('ship','address')
RANK = dict(new=0, seen=1, skip=2, sent=2)


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',',':'))


def create(root, name):
    path = root/(name+'.sqlite')
    if name == 'listener':
        with listener.connect(path):
            pass
    elif name == 'seek':
        with seek.connect(path, starter=False):
            pass
    elif name == 'leads':
        with leads.connect(path):
            pass
    elif name == 'video':
        video(path, {'action':'list'})
    else:
        from .fanpage import Fanpage
        Fanpage(path)


def prepare(db):
    listener.tables(db, 'ears.')
    for alias,table in (('clips','projects'),('shop','products')):
        db.execute(f'CREATE TABLE IF NOT EXISTS {alias}.sync_ids (id INTEGER PRIMARY KEY, uid TEXT UNIQUE)')
        db.execute(f'''INSERT INTO {alias}.sync_ids SELECT id,lower(hex(randomblob(16))) FROM {alias}.{table}
                       WHERE id NOT IN (SELECT id FROM {alias}.sync_ids)''')


def collect(db, root):
    listener.settle(db, 'ears.')
    data = {'love/'+pid:True for pid in favorites.read(root)}
    data.update({'name/'+slug:name for slug,name in native.group_names(root).items()})
    for kind,words,on in db.execute('SELECT kind,words,enabled FROM ears.rules'):
        data['rule/'+encode([kind,words])] = on
    for *key,state in db.execute('SELECT kind,words,content,state FROM ears.heard'):
        data['heard/'+encode(key)] = state
    for want in db.execute('SELECT words,days,zone FROM hunt.wants'):
        data['want/'+encode(want)] = True
    data.update({'mark/'+post:state for post,state in db.execute('SELECT post,state FROM hunt.marks')})
    data.update({'deal/'+ident:state for ident,state in db.execute('SELECT id,state FROM pairs.deals')})
    for uid,*values in db.execute(f'SELECT uid,{PROJECT} FROM clips.projects JOIN clips.sync_ids USING(id)'):
        data['video/'+uid] = values
    for uid,*values in db.execute(f'SELECT uid,{PRODUCT} FROM shop.products JOIN shop.sync_ids USING(id)'):
        data['product/'+uid] = values
    data.update({'shop/'+k:v for k,v in db.execute('SELECT name,value FROM shop.settings') if k in SHOP and v})
    return data


def merge(key, here, there):
    """Settle what both Macs changed. Ellipsis means the owner has to choose."""
    kind = key.partition('/')[0]
    if kind == 'heard':
        return max(here or 0, there or 0)
    if kind == 'deal':
        return here if RANK.get(here,-1) > RANK.get(there,-1) else there
    if kind == 'video' and here and there:
        return here if here[2] > there[2] else there
    return there if kind in ('love','name','rule','want','mark') else ...


def row(db, alias, table, columns, uid, values):
    if not re.fullmatch('[a-f0-9]{32}', uid):
        raise ValueError('Sai mã bản ghi.')
    found = db.execute(f'SELECT id FROM {alias}.sync_ids WHERE uid=?', (uid,)).fetchone()
    if values is None:
        if found:
            db.execute(f'DELETE FROM {alias}.{table} WHERE id=?', found)
        return
    marks = ','.join('?'*len(values))
    if found and db.execute(f'UPDATE {alias}.{table} SET ({columns})=({marks}) WHERE id=?', (*values,found[0])).rowcount:
        return
    created = db.execute(f'INSERT INTO {alias}.{table}({columns}) VALUES ({marks})', values).lastrowid
    db.execute(f'INSERT OR REPLACE INTO {alias}.sync_ids VALUES (?,?)', (created,uid))


def apply(db, root, key, value):
    kind, _, ident = key.partition('/')
    if value is None and not key.startswith(DELETABLE):
        return  # These are never deleted, so the other Mac just has not learned it.
    if kind == 'love':
        favorites.change(root, ident, bool(value))
    elif kind == 'name':
        native.save_names(root, {ident:value})
    elif kind == 'rule':
        rule = json.loads(ident)
        ids = db.execute('SELECT id FROM ears.rules WHERE kind=? AND words=?', rule).fetchall()
        if value is None:
            db.executemany('DELETE FROM ears.alerts WHERE rule=?', ids)
            db.executemany('DELETE FROM ears.rules WHERE id=?', ids)
        elif ids:
            db.executemany('UPDATE ears.rules SET enabled=? WHERE id=?', [(value,i) for i, in ids])
        else:
            added = db.execute('INSERT INTO ears.rules(kind,words,enabled) VALUES (?,?,?)', (*rule,value)).lastrowid
            db.execute('INSERT OR IGNORE INTO ears.fresh VALUES (?)', (added,))
    elif kind == 'heard':
        db.execute('INSERT OR REPLACE INTO ears.heard VALUES (?,?,?,?)', (*json.loads(ident),value))
    elif kind == 'want':
        want = json.loads(ident)
        db.execute('DELETE FROM hunt.wants WHERE words=? AND days=? AND zone=?', want)
        if value:
            db.execute('INSERT INTO hunt.wants(words,days,zone) VALUES (?,?,?)', want)
    elif kind == 'mark':
        db.execute('INSERT OR REPLACE INTO hunt.marks VALUES (?,?)', (ident,value))
    elif kind == 'deal':
        if value not in RANK:
            raise ValueError('Trạng thái không hợp lệ.')
        db.execute("""INSERT INTO pairs.deals VALUES (?,?,strftime('%s','now'))
                      ON CONFLICT(id) DO UPDATE SET state=excluded.state""", (ident,value))
    elif kind == 'video':
        row(db, 'clips', 'projects', PROJECT, ident, value)
    elif kind == 'product':
        row(db, 'shop', 'products', PRODUCT, ident, value)
    elif kind == 'shop' and ident in SHOP:
        db.execute('INSERT OR REPLACE INTO shop.settings VALUES (?,?)', (ident,value or ''))
    else:
        raise ValueError('Loại dữ liệu không hỗ trợ.')
