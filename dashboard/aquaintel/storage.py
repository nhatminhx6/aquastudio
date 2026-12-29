"""What the app has saved, day by day, and permanent deletion of chosen parts."""
import json
import shutil
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime

from . import sync as dbsync
from .__main__ import Store
from .deep import Answers

# A part is one archive on one day. Hunting keeps adding to the same archive, so it spans several.
KEPT = (('cash', 'Sổ thu chi', 'cashbook', 'entries'), ('video', 'Dự án video', 'video', 'projects'),
        ('fanpage', 'Tin nhắn và bình luận Fanpage', 'fanpage', 'items'),
        ('supply', 'Nguồn sỉ', 'suppliers', 'sites'))


def size(path):
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob('*') if p.is_file())


def count(path, query):
    if not path.is_file():
        return 0
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
        try:
            return db.execute(query).fetchone()[0]
        except sqlite3.OperationalError:
            return 0  # The tab that owns this table was never opened.


def scanning(root, job):
    """The archive being written now. The web version must also respect the Mac app's scan."""
    if job.proc and job.output:
        return job.output.relative_to(root).as_posix()
    file = root/'ui'/'embedded.json'
    record = json.loads(file.read_text()) if file.is_file() else {}
    return record.get('key') if record.get('active') else None


def parts(root):
    from .ui import archives, saved_ns, seen_at
    found = {}
    for key, folder in archives(root).items():
        saved = saved_ns(folder)
        days = defaultdict(list)
        for row in json.loads((folder/'posts.json').read_text()):
            seen = datetime.fromisoformat(seen_at(row, saved)[0]).astimezone()
            days[seen.date().isoformat()].append((seen, row))
        total = sum(map(len, days.values()))
        for day, rows in days.items():
            found[key, day] = dict(
                key=key, day=day, ids={str(r['id']) for _, r in rows}, posts=len(rows),
                comments=sum(len(r.get('comments') or []) for _, r in rows),
                since=min(s for s, _ in rows).isoformat(), until=max(s for s, _ in rows).isoformat(),
                bytes=round(size(folder)*len(rows)/total),
                group=folder.parent.name if folder.name != 'public' else folder.parents[1].name,
                kind='scan')
            pieces = key.split('/')
            if pieces[1] == 'imports':
                found[key, day].update(kind='import', group=pieces[0])
            elif pieces[:2] == ['ui', 'hunt']:
                found[key, day]['kind'] = 'hunt'
    return found


def mirrored(root):
    ids = set()
    for key in dbsync.remote_index(root)[0]:
        ids.update(str(r['id']) for r in dbsync.remote_rows(root, key))
    return ids


def extras(root):
    alerts, radar = root/'listener.sqlite', root/'radar.sqlite'
    items = [dict(id='alerts', name='Tin báo chuông', count=count(alerts, 'SELECT count(*) FROM alerts WHERE payload IS NOT NULL'),
                  bytes=size(alerts) if alerts.is_file() else 0, tab='listener', removable=True),
             dict(id='radar', name='Tín hiệu Khách tiềm năng', count=count(radar, 'SELECT count(*) FROM radar'),
                  bytes=size(radar) if radar.is_file() else 0, tab='radar', removable=True)]
    for tab, name, file, table in KEPT:
        path = root/(file+'.sqlite')
        where = " WHERE removed=0 AND kind IN ('in','out','fee')" if table == 'entries' else ''
        items.append(dict(id=tab, name=name, count=count(path, f'SELECT count(*) FROM {table}{where}'),
                          bytes=size(path) if path.is_file() else 0, tab=tab, removable=False))
    return items


def overview(root, job, rows):
    found = parts(root)
    busy = scanning(root, job)
    days = {}
    for part in found.values():
        day = days.setdefault(part['day'], dict(day=part['day'], parts=0, bytes=0, ids=set()))
        day['parts'] += 1
        day['bytes'] += part['bytes']
        day['ids'] |= part['ids']
    # A post belongs to the day it was first seen. Every later scan sees it again.
    fresh = defaultdict(list)
    for row in rows():
        fresh[datetime.fromisoformat(row['seen_at']).astimezone().date().isoformat()].append(row)
    for name, day in days.items():
        new = fresh.get(name, [])
        kinds = Counter(c for r in new for c in r.get('market_categories') or [])
        intents = [set((r.get('classification') or {}).get('intents') or []) for r in new]
        day.update(posts=len(day.pop('ids')), new=len(new), categories=dict(kinds.most_common()),
                   buying=sum('buy' in i for i in intents), selling=sum(bool(i & {'sell', 'clearance'}) for i in intents),
                   priced=sum(bool(r.get('prices') or r.get('offers')) for r in new),
                   comments=sum(len(r.get('comments') or []) for r in new))
    remote = mirrored(root)
    return dict(
        total=size(root), posts=len(set().union(remote, *(p['ids'] for p in found.values()))), mirrored=len(remote),
        days=sorted(days.values(), key=lambda d: d['day'], reverse=True),
        parts=sorted(({k: v for k, v in p.items() if k != 'ids'} | dict(busy=p['key'] == busy) for p in found.values()),
                     key=lambda p: p['until'], reverse=True),
        extras=extras(root), paired=paired(root))


def paired(root):
    if not (root/'sync.sqlite').is_file():
        return False
    cfg = dbsync.status(root)
    return bool(cfg.get('paired_role')) or cfg['role'] == 'hub'


def chosen(root, job, body):
    wanted = body.get('parts', [])
    names = body.get('extras', [])
    if (not isinstance(wanted, list) or not isinstance(names, list) or not wanted and not names
            or not all(isinstance(w, list) and len(w) == 2 and all(isinstance(x, str) for x in w) for w in wanted)):
        raise ValueError('Chọn mục cần xóa.')
    if not set(names) <= {'alerts', 'radar'}:
        raise ValueError('Mục này không xóa được ở đây.')
    found = parts(root)
    wanted = {tuple(w) for w in wanted}
    if not wanted <= found.keys():
        raise ValueError('Dữ liệu đã thay đổi. Hãy tải lại.')
    busy = scanning(root, job)
    if any(key == busy for key, _ in wanted):
        raise ValueError('Có lượt đang quét trong mục đã chọn. Dừng thu thập hoặc bỏ chọn lượt đó.')
    ids = set().union(*(found[w]['ids'] for w in wanted))
    left = mirrored(root).union(*(p['ids'] for w, p in found.items() if w not in wanted))
    summary = dict(parts=len(wanted), posts=len(ids), gone=len(ids-left), bytes=sum(found[w]['bytes'] for w in wanted),
                   rows=sum(found[w]['posts'] for w in wanted))
    return found, wanted, names, left, summary


def erase(folder, ids, whole, root, keep_shell):
    if whole and not keep_shell:
        shutil.rmtree(folder)
        parent = folder.parent
        while parent != root and parent != root/'ui' and not any(parent.iterdir()):
            parent.rmdir()
            parent = parent.parent
        return
    if not (folder/'checkpoint.sqlite').is_file():
        raise ValueError('Bản lưu thiếu dữ liệu gốc, chưa xóa từng phần được.')
    store = Store(folder)
    try:
        with store.db:
            if whole:
                store.db.execute('DELETE FROM posts')
                store.db.execute('DELETE FROM excluded')
            else:
                store.db.executemany('DELETE FROM posts WHERE id=?', [(i,) for i in ids])
        store.export()
        store.db.execute('VACUUM')
    finally:
        store.db.close()


def remove(root, job, body):
    with job.lock:  # Keeps a scan from starting or writing meanwhile.
        found, wanted, names, left, summary = chosen(root, job, body)
        if body.get('rows') != summary['rows']:
            raise ValueError('Dữ liệu vừa thay đổi. Kiểm tra lại rồi xóa.')
        folders = defaultdict(set)
        for key, day in wanted:
            folders[key].add(day)
        # Another Mac reads a missing archive as damage and stops syncing. An empty one is a clear deletion.
        shell = paired(root)
        for key, days in folders.items():
            whole = days == {d for k, d in found if k == key}
            erase(root/key, set().union(*(found[key, d]['ids'] for d in days)), whole, root, shell)
        if hasattr(job, 'known'):
            job.known = (None, frozenset())  # Hunting must not count deleted posts as known.
        labels = root/'classification.sqlite'
        if wanted and labels.is_file():
            with closing(sqlite3.connect(labels, timeout=15)) as db:
                with db:
                    old = {r[0] for r in db.execute("SELECT post_id FROM labels WHERE method='local'")}-left
                    db.executemany("DELETE FROM labels WHERE method='local' AND post_id=?", [(i,) for i in old])
                db.execute('VACUUM')
        Answers(root/'deep.sqlite').forget(set().union(*(found[w]['ids'] for w in wanted))-left)
        if 'alerts' in names and (root/'listener.sqlite').is_file():
            with closing(sqlite3.connect(root/'listener.sqlite', timeout=15)) as db:
                with db:
                    # The bare row stays, or the next check of saved posts would ring for it again.
                    db.execute('UPDATE alerts SET payload=NULL,seen=1')
                db.execute('VACUUM')
        if 'radar' in names and (root/'radar.sqlite').is_file():
            with closing(sqlite3.connect(root/'radar.sqlite', timeout=15)) as db, db:
                db.execute('DELETE FROM radar')
        return summary


def erase_posts(root, job, ids):
    """Delete chosen posts from every archive on this Mac, also while a scan is running."""
    from .ui import archives, bury
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
        raise ValueError('Chọn bài cần xóa.')
    ids = set(ids)
    with job.lock:
        if scanning(root, job) and not hasattr(job, 'rec'):
            raise ValueError('App trên Mac đang quét. Xóa trong app hoặc dừng thu thập trước.')
        found = {}
        for key, folder in archives(root).items():
            found[key] = folder, {str(r['id']) for r in json.loads((folder/'posts.json').read_text())}
        if not ids <= mirrored(root).union(*(saved for _, saved in found.values())):
            raise ValueError('Dữ liệu đã thay đổi. Hãy tải lại.')
        bury(ids)  # First, so an interrupted deletion never shows a post again.
        current = job.output.relative_to(root).as_posix() if job.output else None
        shell = paired(root)
        for key, (folder, saved) in found.items():
            if ids & saved:
                erase(folder, ids & saved, saved <= ids, root, shell or key == current)
        Answers(root/'deep.sqlite').forget(ids)
        for name, query, values in (
                ('classification', 'DELETE FROM labels WHERE post_id=?', [(i,) for i in ids]),
                ('listener', "UPDATE alerts SET payload=NULL,seen=1 WHERE source=? OR substr(source,1,length(?)+1)=?||'/'", [(i, i, i) for i in ids])):
            path = root/(name+'.sqlite')
            if path.is_file():
                with closing(sqlite3.connect(path, timeout=15)) as db:
                    with db:
                        db.executemany(query, values)
                    db.execute('VACUUM')


def storage(root, job, body, rows):
    action = body.get('action', 'list')
    if action == 'list':
        return overview(root, job, rows)
    if action == 'check':
        return chosen(root, job, body)[4]
    if action == 'delete':
        removed = remove(root, job, body)
        return dict(overview(root, job, rows), removed=removed)
    raise ValueError('Lệnh không hợp lệ.')
