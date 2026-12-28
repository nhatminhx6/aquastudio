"""Persistent job state for AquaIntel's embedded WebKit collector."""
import argparse
import json
import random
import re
import time
import threading
import uuid
from datetime import datetime
from pathlib import Path
from .demand import catalog, prepare
from .prices import fold, quotes, terms
from .fishprices import fish_quotes
from .classification import classify
from .__main__ import Store, group
from .refine import refine
from .dupes import opened


# Hunting reads the newest posts and leaves a group after this many old ones in a row.
# Pinned posts sit on top, so one old post says nothing.
OLD_IN_A_ROW = 5
OLD_DAYS = 3
# Newest first means a known post on top leaves nothing new below it. A recent pinned post
# breaks that, so every few rounds, and after any cut-short visit, the group is read deeper.
DEEP_EVERY = 5
# Reading back over several days takes far more posts than a normal run.
SWEEP_LIMIT = 600


def posted(row):
    try:
        return datetime.fromisoformat(row.get('published_at') or '').timestamp()
    except ValueError:
        return None


def stale(row, days=OLD_DAYS):
    at = posted(row)
    return at is not None and time.time()-at > days*86400


def group_names(root):
    """Names seen on Facebook, by the slug in the group link."""
    path = root/'group_names.json'
    return json.loads(path.read_text()) if path.exists() else {}


def name_group(root, slug, title):
    """Remember the name in a page title such as "(3) Hội cá cảnh | Facebook"."""
    found = re.fullmatch(r'(?:\(\d+\+?\)\s*)?(.+?)\s*\|\s*Facebook', ' '.join(title.split())) if isinstance(title, str) else None
    names = group_names(root)
    if not found or names.get(slug) == found[1][:200]:
        return
    save_names(root, {slug: found[1][:200]})


def save_names(root, names):
    path = root/'group_names.json'
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(group_names(root), **names), ensure_ascii=False))
    tmp.replace(path)


class EmbeddedJob:
    proc = None
    known = (None, frozenset())
    on_rows = None  # Sees every scanned post, including those a filter drops.

    def __init__(self, base: Path):
        self.base = base
        self.lock = threading.RLock()
        self.file = base / 'embedded.json'
        self.rec = json.loads(self.file.read_text()) if self.file.exists() else {}
        self.output = base.parent / self.rec['key'] if self.rec else None
        if self.rec.get('active'):
            if self.scheduled:
                # Keep the same checkpoint, invalidate the previous WebKit session.
                self.rec.update(token=uuid.uuid4().hex, message='Đang tải lại nhóm…')
                self.save()
            else:
                self.finish('Đã gián đoạn. Bấm Tiếp tục để thu thập tiếp.')

    @property
    def scheduled(self):
        return self.rec.get('schedule', {}).get('enabled', False)

    @staticmethod
    def slugs(urls):
        if not isinstance(urls, list) or not 1 <= len(urls) <= 10:
            raise ValueError('Nhập từ 1 đến 10 link nhóm, mỗi dòng một link.')
        groups = []
        for i, url in enumerate(urls, 1):
            try:
                slug = group(url.strip() if isinstance(url, str) else '')
            except argparse.ArgumentTypeError as exc:
                raise ValueError(f'Nhóm {i} · {exc}') from exc
            if slug.lower() in {g.lower() for g in groups}:
                raise ValueError(f'Nhóm {i} bị trùng.')
            groups.append(slug)
        return groups

    @property
    def days(self):
        """How far back this run reads, or None when it is not a sweep."""
        return (self.rec.get('schedule') or {}).get('days')

    def sweep(self, urls, days):
        """Read every post of the last days once. A running schedule waits and then goes on."""
        with self.lock:
            if type(days) is not int or not 1 <= days <= 30:
                raise ValueError('Chọn từ 1 đến 30 ngày.')
            groups, before = self.slugs(urls), None
            if self.rec.get('active') and not self.scheduled:
                raise ValueError('Đang thu thập. Chờ xong hoặc bấm Dừng rồi quét.')
            if self.scheduled:
                plan = self.rec['schedule']
                before = plan.get('before') if self.days else dict(options=self.rec['options'], plan=dict(plan, results=[], next_at=None))
                self.stop()
            self._begin(dict(limit=SWEEP_LIMIT, comments=False), dict(enabled=True, groups=groups, minutes=1, results=[], next_at=None,
                                                                     hunt=True, days=days, before=before))

    def restore(self):
        """Bring back the schedule that a sweep put on hold."""
        before = self.rec['schedule'].get('before')
        if before:
            plan = before['plan']
            self.rec.update(options=before['options'], schedule=dict(plan, enabled=True, next_at=time.time()+plan['minutes']*60))
        else:
            self.rec['schedule'].update(enabled=False, next_at=None)

    def schedule(self, options):
        with self.lock:
            replace = options.get('replace') is True
            if not replace and (self.scheduled or self.rec.get('active')):
                raise ValueError('Dừng lượt hiện tại trước khi bật lịch.')
            urls = options.get('urls')
            minutes = options.get('minutes')
            groups = self.slugs(urls)
            if type(minutes) is not int or not 1 <= minutes <= 10080:
                raise ValueError('Chọn thời gian chờ từ 1 đến 10.080 phút.')
            plan = dict(enabled=True, groups=groups, minutes=minutes, results=[], next_at=None)
            if options.get('hunt') is True:
                if minutes < 2:
                    raise ValueError('Săn tin mới cần nghỉ ít nhất 2 phút để Facebook không hạn chế tài khoản.')
                plan.update(hunt=True, round=0, groupsRead={})
                options = dict(options, survey='normal', priceOnly=False)
            if replace:
                self.stop()  # Only once the new plan is valid.
            self._begin(options, plan)

    def _begin(self, options, plan):
        slug = plan['groups'][len(plan['results'])]
        self.start(dict(options, hunt=bool(plan.get('hunt')), url=f'https://www.facebook.com/groups/{slug}/'), plan=plan)


    @property
    def hunting(self):
        return bool((self.rec.get('options') or {}).get('hunt'))

    def known_ids(self):
        """Every saved post of this group, whichever run found it."""
        if self.known[0] != self.rec['token']:
            slug, ids = self.output.parent.name, set()
            for root, pattern in ((self.base, f'*/{slug}/*/posts.json'), (self.base.parent, f'{slug}/**/posts.json')):
                for path in root.glob(pattern):
                    ids.update(str(r['id']) for r in json.loads(path.read_text()))
            self.known = (self.rec['token'], ids)
        return self.known[1]

    def erased(self):
        """Posts deleted by hand. They count as known and are never saved again."""
        path = self.base.parent/'aggregate_excluded.json'
        return set(json.loads(path.read_text())) if path.exists() else set()

    def deep(self):
        plan = self.rec['schedule']
        return plan.get('round', 0) % DEEP_EVERY == 0 or not self.reading().get('complete')

    def reading(self):
        """What the last visit of this group learned."""
        return self.rec['schedule'].setdefault('groupsRead', {}).setdefault(self.output.parent.name, dict(complete=False, pinned=[]))

    def caught_up(self):
        return self.rec['streak'] >= OLD_IN_A_ROW or not self.days and (self.rec.get('reached', False) and not self.deep())

    def visit(self, row, known):
        pid = row['id']
        self.rec['visited'].append(pid)
        old = stale(row, self.days) if self.days else pid in known or stale(row)
        self.rec['streak'] = self.rec['streak']+1 if old else 0
        if not old:
            self.rec['fresh'].append(pid)
        reading, at = self.reading(), posted(row)
        if self.rec.get('first') is None:
            self.rec['first'] = [pid, at]
        elif at and self.rec['first'][1] and at-self.rec['first'][1] > 2*3600 and self.rec['first'][0] not in reading['pinned']:
            # Something below it is clearly newer, so it does not sit on top because of its age.
            reading['pinned'] = [*reading['pinned'], self.rec['first'][0]][-10:]
        if pid in known and at and not stale(row) and pid not in reading['pinned']:
            self.rec['reached'] = True

    def run_rows(self):
        """Posts to report for this run. A hunting archive also holds earlier runs."""
        rows = self.rows()
        if self.hunting:
            fresh = set(self.rec.get('fresh', []))
            rows = [r for r in rows if r['id'] in fresh]
        return rows

    def save(self):
        self.base.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.rec))
        tmp.replace(self.file)

    def start(self, options, resume=False, *, plan=None):
        with self.lock:
            if self.rec.get('active') or (self.scheduled and plan is None):
                raise ValueError('Đang thu thập hoặc đã bật lịch.')
            if resume:
                if not self.rec:
                    raise ValueError('Chưa có lượt thu thập.')
            else:
                slug = group(options['url'])
                limit = int(options['limit'])
                if not 1 <= limit <= (SWEEP_LIMIT if plan and plan.get('days') else 100):
                    raise ValueError('Giới hạn từ 1 đến 100 bài.')
                comments = options['comments'] is True
                survey=options.get('survey','normal')
                if survey not in ('normal','demand','discover'):
                    raise ValueError('Chế độ không hợp lệ.')
                keywords = options.get('keywords','').strip() if survey=='demand' or (survey=='normal' and options.get('priceOnly')) else ''
                if survey=='demand':
                    catalog(keywords)
                if survey=='normal' and options.get('priceOnly') and len(keywords)>400:
                    raise ValueError('Tên cá hoặc tên gọi khác, tối đa 400 ký tự.')
                hunt = options.get('hunt') is True and plan is not None
                # One growing archive per group, not a new one every few minutes.
                self.output = self.base / ('hunt' if hunt else uuid.uuid4().hex) / slug / ('comments' if comments else 'posts')
                self.rec = dict(key=self.output.relative_to(self.base.parent).as_posix(),
                                options=dict(url=f'https://www.facebook.com/groups/{slug}/',
                                             survey=survey,keywords=keywords,priceOnly=survey=="normal" and bool(options.get('priceOnly')),limit=limit, comments=comments, mode='saved', hunt=hunt))
            if plan is not None:
                self.rec['schedule'] = plan
            if self.hunting:
                self.rec.update(streak=0, reached=False, first=None)
                for key in ('visited', 'fresh'):
                    self.rec.setdefault(key, [])
            self.rec.update(active=True, token=uuid.uuid4().hex, message='Đang tải nhóm…')
            self.save()

    def finish(self, message):
        with self.lock:
            if self.scheduled and self.rec.get('active'):
                plan = self.rec['schedule']
                if self.hunting:
                    self.reading()['complete'] = self.caught_up()
                results = [*plan['results'], dict(count=len(self.run_rows()), message=message)]
                if len(results) < len(plan['groups']):
                    self.rec['active'] = False
                    self._begin(self.rec['options'], dict(plan, results=results))
                    return
                if plan.get('days'):
                    self.rec['schedule'] = dict(plan, results=results)
                    self.rec.update(active=False, message=f"Đã quét xong {plan['days']} ngày")
                    self.restore()
                    self.save()
                    return
                rest = plan['minutes']
                if plan.get('hunt'):
                    if time.localtime().tm_hour < 6:
                        rest = max(rest, 30)  # Few people post at night.
                    rest *= random.uniform(.9, 1.1)
                plan.update(results=results, next_at=time.time() + rest * 60)
            self.rec.update(active=False, message=message)
            self.save()

    def stop(self):
        with self.lock:
            if self.scheduled and self.days:
                self.rec.update(active=False, message='Đã dừng quét')
                self.restore()
                self.save()
            elif self.scheduled:
                self.rec['schedule'].update(enabled=False, next_at=None)
                self.finish('Đã tắt lịch')
            elif self.rec.get('active'):
                self.finish('Đã dừng')

    def rows(self):
        path = self.output / 'posts.json' if self.output else None
        return json.loads(path.read_text()) if path and path.exists() else []

    def state(self):
        with self.lock:
            rows = self.run_rows()
            plan = self.rec.get('schedule')
            options = self.rec.get('options')
            if options and options.get('limit', 0) > 100:
                options = dict(options, limit=100)  # The page fills its form from this.
            return dict(schedule={k: v for k, v in plan.items() if k != 'before'} if plan else None, rejected=len(self.rec.get('rejected',[])), active=self.rec.get('active', False), key=self.rec.get('key') if rows else None,
                        options=options, message=self.rec.get('message','Sẵn sàng'),
                        rows=rows, downloads=bool(rows) and not self.rec['active'])

    def poll(self):
        with self.lock:
            # Only the native worker drives the clock, even when the UI is on another tab.
            if self.scheduled and not self.rec['active']:
                plan = self.rec['schedule']
                if time.time() >= plan['next_at']:
                    self._begin(self.rec['options'], dict(plan, results=[], next_at=None, round=plan.get('round', 0)+1))
            if not self.rec.get('active'):
                return {}
            if 'excluded' not in self.rec:
                self.rec['excluded'] = []
                if (self.output / 'checkpoint.sqlite').exists():
                    store = Store(self.output)
                    self.rec['excluded'] = list(store.excluded)
                    store.db.close()
            task = dict(self.rec['options'], token=self.rec['token'], excluded=self.rec['excluded']+self.rec.get('rejected',[]))
            if self.hunting:
                return dict(task, url=task['url']+'?sorting_setting=CHRONOLOGICAL', seen=self.rec['visited'])
            return dict(task, excluded=task['excluded']+sorted(self.erased()), seen=[p['id'] for p in self.rows()])

    def batch(self, body):
        with self.lock:
            if not self.rec.get('active') or body['token'] != self.rec['token']:
                raise ValueError('Lượt đã dừng.')
            opts = self.rec['options']
            name_group(self.base.parent, self.output.parent.name, body.get('title'))
            hunting = self.hunting
            erased = self.erased()
            known = self.known_ids() | erased if hunting else ()
            rows = body.get('rows', [])
            if rows:
                rejected = self.rec.setdefault('rejected',[])
                store = Store(self.output)
                dupes = opened(self.base.parent)
                changed = False
                try:
                    if hunting and dupes:
                        known |= dupes.skipped()
                    for row in rows:
                        if (self.caught_up() or len(self.rec['fresh']) >= opts['limit'] if hunting
                                else len(store.ids - store.excluded) >= opts['limit']):
                            break
                        pid = row['id']
                        if not isinstance(pid,str) or not pid.isascii() or not pid.isdecimal():
                            raise ValueError('ID không hợp lệ.')
                        if pid in (self.rec['visited'] if hunting else store.ids) or pid in rejected:
                            continue
                        if pid in erased:
                            if hunting:
                                self.visit(row, known)
                            continue
                        # Filters, alerts and the archive all read the same cleaned post.
                        row = refine(dict(row, source=opts['url']))
                        if dupes and pid not in store.ids and dupes.twin(row):
                            # The same post under another ID. Nothing to save and nothing to ring for.
                            if hunting:
                                self.visit(row, known)
                                self.rec['fresh'] = [i for i in self.rec['fresh'] if i != pid]
                            else:
                                rejected.append(pid)
                            continue
                        if self.on_rows:
                            self.on_rows([dict(id=pid, text=row.get('text'), url=opts['url']+'posts/'+pid+'/',
                                               comments=row.get('comments') if opts['comments'] else None,
                                               **{k: row.get(k) for k in ('published_at','published_precision','collected_at')})])
                        if opts.get('survey') in ('demand','discover'):
                            if not opts['comments']:
                                row['comments']=None
                            if not prepare(row,opts['keywords'],opts['survey']=='discover'):
                                rejected.append(pid)
                                continue
                        elif opts.get('priceOnly'):
                            categories=classify(row)['categories']
                            if 'fish' not in categories and categories!=['unknown']:
                                rejected.append(pid)
                                continue
                            offers = quotes(row,opts['keywords'],opts['comments'])
                            if 'fish' in categories:
                                wanted = [fold(t) for t in terms(opts['keywords'])]
                                fuller = [o for o in fish_quotes(row,opts['comments']) if not wanted or any(
                                    w in fold(' '.join((o['Dòng'],o['Nhóm'],o['Dòng ghi giá']))) for w in wanted)]
                                lines = {o['Dòng ghi giá'] for o in fuller}
                                offers = fuller+[o for o in offers if o['Dòng ghi giá'] not in lines]
                            if not offers:
                                rejected.append(pid)
                                continue
                            row.update(offers=offers, evidence=[o['Dòng ghi giá'] for o in offers],
                                       product=', '.join(dict.fromkeys(o['Dòng'] for o in offers)))
                        row.update(source=opts['url'], url=opts['url']+'posts/'+pid+'/')
                        if not opts['comments']:
                            row.update(comments=None, observed_commenters=None)
                        if hunting:
                            self.visit(row, known)
                        if pid in store.ids:
                            store.refresh(row)
                        else:
                            store.add(row)
                            if dupes:
                                dupes.add(self.rec['key'], row)
                        changed = True
                    if changed:
                        store.export()
                    self.save()
                finally:
                    store.db.close()
                    if dupes:
                        dupes.close()
            n = len(self.rec['fresh']) if hunting else len(self.rows())
            if hunting and self.caught_up():
                self.finish(f'Đã đọc {n} bài trong {self.days} ngày' if self.days else f'Có {n} bài mới' if n else 'Chưa có bài mới')
            elif n >= opts['limit']:
                self.finish('Đã thu đủ số bài')
            elif len(self.rec.get('rejected',[])) >= 500:
                self.finish('Đã bỏ qua 500 bài. Thử đổi bộ lọc hoặc nhóm.')
            elif body.get('done'):
                self.finish(body.get('message') or 'Đã hết bài có thể đọc')
            else:
                self.rec['message'] = body.get('message') or (f'Đã đọc {n} bài' if self.days else f'Đã thấy {n} bài mới' if hunting else f'Đã lưu {n} bài')
