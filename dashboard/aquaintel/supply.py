"""The Nguồn sỉ tab: suppliers with the owner's marks, and a search that runs behind the page.

A search may be started from the app or from another Mac through door.py, which can be two processes. The lock file
says whether one is running, and its progress is kept in the store so that both can show it.
"""
import json
import re
import sqlite3
import threading
from contextlib import closing
from datetime import datetime, timedelta, timezone

from . import suppliers
from .merging import VAGUE

STATES = ('', 'asked', 'buying', 'skip')
NAMES = {'Hồng mi Ấn Độ': 'hồng mi Ấn Độ', 'Hồng mi bóng đêm': 'hồng mi bóng đêm', 'Congo tetra': 'Congo tetra',
         'Red cherry tetra': 'red cherry tetra', 'Phượng hoàng': 'phượng hoàng', 'Pleco / lau kiếng': 'pleco'}


PLAN = dict(day=0, hour=6, since='', slot='', tries=0)     # Monday at 6, the counting starts when it is first seen.
CHECK = 60
TRIES = 2     # A search cut off by a restart is started once more.


class Stopped(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def latest(plan, at):
    """The last planned moment that is not later than now. The hour is that of the clock on the wall."""
    at = at.astimezone().replace(tzinfo=None)
    day = at.date()-timedelta(days=(at.weekday()-plan['day']) % 7)
    slot = datetime.combine(day, datetime.min.time()).replace(hour=plan['hour'])
    return (slot if slot <= at else slot-timedelta(days=7)).astimezone()


def message(supplier):
    """Words to ask for wholesale prices. The owner reads and sends them."""
    fish = [NAMES[f] for f in supplier['fish'] if f in NAMES] or list(NAMES.values())
    return (f"Chào anh/chị, em bên shop cá cảnh Thu Thủy, đang tìm nguồn sỉ lâu dài: {', '.join(fish)}. "
            'Anh/chị cho em xin giá sỉ theo số lượng, size đang có và số lượng tối thiểu mỗi loại với ạ. '
            'Bên mình giao hàng thế nào, cá chết khi giao thì bù ra sao ạ? Em cảm ơn.')


class Desk:
    def __init__(self, data, root, find=suppliers.find, study=suppliers.study):
        self.path, self.root, self.find, self.study = data/'suppliers.sqlite', root, find, study
        self.bare, self.thread = [], None     # Google lets nobody store these shops, so they last as long as the app.

    def open(self):
        db = suppliers.opened(self.path)
        db.executescript('''CREATE TABLE IF NOT EXISTS marks(url TEXT PRIMARY KEY, state TEXT NOT NULL, note TEXT NOT NULL, at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS run(id INTEGER PRIMARY KEY, payload TEXT NOT NULL);''')
        return db

    def progress(self, db):
        row = db.execute('SELECT payload FROM run WHERE id=1').fetchone()
        run = json.loads(row[0]) if row else dict(started='', finished='', message='', problems=[], stop=False)
        run['running'] = suppliers.busy(self.path)
        if not run['running'] and run['started'] and not run['finished']:
            run['message'] = 'Lần tìm trước bị ngắt giữa chừng. Mối đã đọc vẫn được giữ.'
        return run

    def plan(self, db):
        row = db.execute('SELECT payload FROM run WHERE id=2').fetchone()
        return {**PLAN, **(json.loads(row[0]) if row else {})}

    @property
    def clock(self):
        """Its lock is held for as long as the background server keeps the weekly schedule."""
        return self.path.with_name('suppliers-clock.sqlite')

    def due(self, db, at=None):
        """Whether the weekly search must start now. Also counts the try."""
        plan, at = self.plan(db), at or datetime.now(timezone.utc)
        if plan['day'] is None:
            return False
        if not plan['since']:
            self.tell(db, 2, since=at.isoformat())
            return False
        slot, run = latest(plan, at), self.progress(db)
        if slot <= datetime.fromisoformat(plan['since']) or run['running']:
            return False
        # A search by hand after the planned moment serves as well.
        if run['started'] and run['finished'] and datetime.fromisoformat(run['started']) >= slot:
            return False
        tries = plan['tries'] if plan['slot'] == slot.isoformat() else 0
        if tries >= TRIES:
            return False
        self.tell(db, 2, slot=slot.isoformat(), tries=tries+1)
        return True

    def tell(self, db, row=1, **changes):
        # The other process may have asked to stop meanwhile, so the row is read and written in one step.
        with db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT payload FROM run WHERE id=?', (row,)).fetchone()
            run = {**(json.loads(old[0]) if old else {}), **changes}
            db.execute('INSERT OR REPLACE INTO run VALUES (?,?)', (row, json.dumps(run, ensure_ascii=False)))
        return run

    def listing(self, db):
        found = suppliers.grouped(db)
        marks = {url: dict(state=state, note=note, at=at) for url, state, note, at in db.execute('SELECT url,state,note,at FROM marks')}
        rows = []
        for s in found:
            places = [*s['sites'], *(p['url'] for p in s['pages'])]
            # Suppliers marked apart may turn out to be one. The latest word counts.
            mark = max((marks[u] for u in places if u in marks), key=lambda m: m['at'], default=dict(state='', note=''))
            rows.append(dict(s, state=mark['state'], note=mark['note'], message=message(s), wanted=[f for f in s['fish'] if f not in VAGUE]))
        keys, plan = suppliers.keys_of(self.root), self.plan(db)
        plan = dict(day=plan['day'], hour=plan['hour'], alive=suppliers.busy(self.clock))
        return dict(plan=plan, suppliers=rows, run=self.progress(db), keys={k: bool(v) for k, v in keys.items()},
                    maps=suppliers.unknown_only(self.bare, found))

    def mark(self, db, body):
        state, note = body.get('state'), body.get('note')
        if state not in STATES or not isinstance(note, str) or len(note) > 500:
            raise ValueError('Trạng thái hoặc ghi chú không hợp lệ.')
        chosen = next((s for s in suppliers.grouped(db) if s['key'] == body.get('key')), None)
        if not chosen:
            raise ValueError('Mối này không còn trong danh sách.')
        with db:
            db.executemany('INSERT OR REPLACE INTO marks VALUES (?,?,?,?)',
                           [(u, state, note.strip(), now()) for u in (*chosen['sites'], *(p['url'] for p in chosen['pages']))])

    def start(self):
        lock = suppliers.turn(self.path)     # Taken here, so that a second click gets its answer at once.
        try:
            with closing(self.open()) as db:
                self.tell(db, started=now(), finished='', message='Đang tìm…', problems=[], stop=False)
            self.thread = threading.Thread(target=self.work, args=(lock,), daemon=True)
            self.thread.start()
        except BaseException:
            lock.close()
            raise

    def work(self, lock):
        try:
            with closing(self.open()) as db:
                def say(text):
                    if self.tell(db, message=text).get('stop'):
                        raise Stopped
                problems = []
                try:
                    say('Đang tìm trên Google Maps và web…' if any(suppliers.keys_of(self.root).values()) else 'Đang đọc các web đã biết…')
                    _, self.bare, problems = self.find(db, suppliers.keys_of(self.root), say=lambda text: say('Đọc trang chủ '+text))
                    say('Đang đọc trang trong của từng web, mất vài phút…')
                    problems += self.study(db, say=say)
                    ending = 'Tìm xong.'
                except Stopped:
                    ending = 'Đã dừng. Mối đã đọc vẫn được giữ.'
                except Exception as error:     # Shown on the page, a thread has nowhere else to report.
                    ending = 'Bị lỗi, chưa tìm xong.'
                    problems.append(str(error) or type(error).__name__)
                self.tell(db, finished=now(), message=ending, problems=problems[:20])
        finally:
            lock.close()

    def handle(self, body):
        action = body.get('action', 'list')
        if action == 'run':
            self.start()
        elif action == 'key':
            suppliers.save_key(self.root, *self.key(body))
        elif action not in ('list', 'mark', 'add', 'stop', 'plan'):
            raise ValueError('Lệnh không hợp lệ.')
        with closing(self.open()) as db:
            if action == 'mark':
                self.mark(db, body)
            elif action == 'add':
                if not isinstance(body.get('link'), str) or len(body['link']) > 1000:
                    raise ValueError('Link không hợp lệ.')
                suppliers.add(db, body['link'].strip())
            elif action == 'plan':
                day, hour = body.get('day'), body.get('hour')
                if day is not None and (type(day) is not int or not 0 <= day <= 6) or type(hour) is not int or not 0 <= hour <= 23:
                    raise ValueError('Lịch không hợp lệ.')
                self.tell(db, 2, day=day, hour=hour, since=now())
            elif action == 'stop':
                self.tell(db, stop=True)
            return self.listing(db)

    @staticmethod
    def key(body):
        name, value = body.get('name'), body.get('value')
        if name not in suppliers.KEYS or not isinstance(value, str):
            raise ValueError('Khóa không hợp lệ.')
        return name, re.sub(r'\s', '', value)


def watch(desk, start, done, check=CHECK):
    """Keep the weekly schedule until done is set. start() asks for a search in the same way as the button does."""
    lock = None
    while not done.is_set():
        try:
            lock = lock or suppliers.turn(desk.clock)
            with closing(desk.open()) as db:
                due = desk.due(db)
            if due:
                start()
        except Exception as error:     # The next minute may go better. The server must stay up for the phone.
            print('Lịch Nguồn sỉ:', error or type(error).__name__, flush=True)
        done.wait(check)
    if lock:
        lock.close()
