"""Find one post shared under several IDs, such as the same text copied to many groups.

data/dupes.sqlite is only an index: a hash of the text, the date and the image names of every saved post. It follows
the archives, so deleting it loses nothing but the list of skipped IDs, and the next scan builds it again.
"""
import hashlib
import json
import re
import sqlite3
import sys
import unicodedata
from datetime import datetime

from .refine import tidy

WINDOW = 24*3600  # A later repost may be a new batch of fish.
SHORT = 20  # Without images, a few common words such as "ib em" prove nothing.


def plain(text):
    """The words and numbers alone, without case, punctuation or emoji."""
    return ' '.join(re.sub(r'[\W_]+', ' ', unicodedata.normalize('NFC', text or '').casefold()).split())


def pictures(row):
    """Facebook keeps the file name of a shared image, while the rest of its link changes."""
    return {str(i).split('?')[0].rsplit('/', 1)[-1] for i in row.get('images') or []}


def posted(row):
    try:
        return datetime.fromisoformat(row.get('published_at') or '').timestamp()
    except ValueError:
        return None


def mark(row):
    """(hash, time, images, whether text alone is enough), or None when the post cannot be compared."""
    words, at = plain(row.get('text')), posted(row)
    if not words or at is None:
        return None
    return hashlib.sha256(words.encode()).hexdigest(), at, pictures(row), len(words) >= SHORT and not row.get('truncated')


def same(a, b):
    if a[0] != b[0] or abs(a[1]-b[1]) > WINDOW:
        return False
    return bool(a[2] & b[2]) or not a[2] and not b[2] and a[3] and b[3]


def repeats(rows, keep=()):
    """(copy, kept post) for saved posts. The earliest one stays, and so does everything in keep."""
    kept, found = {}, []
    for row, own in sorted(((r, m) for r in rows if (m := mark(r))), key=lambda item: (item[1][1], str(item[0]['id']))):
        twins = kept.setdefault(own[0], [])
        twin = next((r for r, m in twins if same(own, m)), None)
        if twin and str(row['id']) not in keep:
            found.append((row, twin))
        else:
            twins.append((row, own))
    return found


class Dupes:
    def __init__(self, root):
        self.root = root
        self.db = sqlite3.connect(root/'dupes.sqlite', timeout=15)
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS prints(id TEXT, source TEXT, hash TEXT, at REAL, images TEXT, enough INTEGER, PRIMARY KEY(id,source));
            CREATE INDEX IF NOT EXISTS prints_hash ON prints(hash);
            CREATE INDEX IF NOT EXISTS prints_source ON prints(source);
            CREATE TABLE IF NOT EXISTS sources(source TEXT PRIMARY KEY, stamp INTEGER);
            CREATE TABLE IF NOT EXISTS skipped(id TEXT PRIMARY KEY, twin TEXT);''')
        try:
            self.follow()
        except BaseException:
            self.db.close()
            raise

    def follow(self):
        """Read again only the archives that changed since last time, here or on a synced Mac."""
        from . import sync as dbsync  # These two import the collector, which imports this file.
        from .ui import archives
        folders = archives(self.root)
        mirrors, hidden = dbsync.remote_index(self.root)
        path = self.root/'aggregate_excluded.json'
        self.gone = hidden | (set(json.loads(path.read_text())) if path.exists() else set())
        now = {key: (folder/'posts.json').stat().st_mtime_ns for key, folder in folders.items()} | mirrors
        old = dict(self.db.execute('SELECT source,stamp FROM sources'))
        with self.db:
            for key in old.keys()-now.keys():
                self.db.execute('DELETE FROM prints WHERE source=?', (key,))
                self.db.execute('DELETE FROM sources WHERE source=?', (key,))
            for key, stamp in now.items():
                if old.get(key) == stamp:
                    continue
                rows = json.loads((folders[key]/'posts.json').read_text()) if key in folders else dbsync.remote_rows(self.root, key)
                self.db.execute('DELETE FROM prints WHERE source=?', (key,))
                for row in rows:
                    self.put(key, tidy(row))
                self.db.execute('INSERT OR REPLACE INTO sources VALUES (?,?)', (key, stamp))

    def put(self, key, row):
        own = mark(row) or ('', None, set(), False)  # Still listed, so its ID counts as saved.
        self.db.execute('INSERT OR REPLACE INTO prints VALUES (?,?,?,?,?,?)',
                        (str(row['id']), key, own[0], own[1], json.dumps(sorted(own[2])), own[3]))

    def saved(self, pid):
        return pid not in self.gone and self.db.execute('SELECT 1 FROM prints WHERE id=?', (pid,)).fetchone() is not None

    def twin(self, row):
        """The saved post that this new one repeats, or None. In doubt or on a busy index, the post is saved."""
        try:
            return self.search(row)
        except sqlite3.Error as exc:
            print('dupes:', exc, file=sys.stderr, flush=True)
            return None

    def search(self, row):
        pid = str(row['id'])
        if self.saved(pid):
            return None  # Already saved under its own ID, so it only gets refreshed.
        before = self.db.execute('SELECT twin FROM skipped WHERE id=?', (pid,)).fetchone()
        if before and self.saved(before[0]):
            return before[0]  # "1 ngày" read later is less exact than the first date.
        own = mark(row)
        if not own:
            return None
        for other, at, images, enough in self.db.execute('SELECT id,at,images,enough FROM prints WHERE hash=?', (own[0],)):
            if other not in self.gone and same(own, (own[0], at, set(json.loads(images)), enough)):
                with self.db:
                    self.db.execute('INSERT OR REPLACE INTO skipped VALUES (?,?)', (pid, other))
                return other
        return None

    def skipped(self):
        return {r[0] for r in self.db.execute('SELECT id FROM skipped')}

    def add(self, key, row):
        """A post saved during this scan, so that a copy in the same batch is caught too."""
        try:
            with self.db:
                self.put(key, row)
        except sqlite3.Error as exc:
            print('dupes:', exc, file=sys.stderr, flush=True)

    def close(self):
        self.db.close()


def opened(root):
    """The index, or None. A broken index must never stop collection."""
    try:
        return Dupes(root)
    except (sqlite3.Error, OSError, ValueError) as exc:
        print('dupes:', exc, file=sys.stderr, flush=True)
        return None
