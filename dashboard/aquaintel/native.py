"""Persistent job state for AquaIntel's embedded WebKit collector."""
import json
import threading
import uuid
from pathlib import Path
from .demand import catalog, prepare
from .prices import quotes, terms
from .__main__ import Store, group


class EmbeddedJob:
    proc = None

    def __init__(self, base: Path):
        self.base = base
        self.lock = threading.RLock()
        self.file = base / 'embedded.json'
        self.rec = json.loads(self.file.read_text()) if self.file.exists() else {}
        self.output = base.parent / self.rec['key'] if self.rec else None
        if self.rec.get('active'):
            self.finish('Đã gián đoạn. Bấm Tiếp tục để thu thập tiếp.')

    def save(self):
        self.base.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.rec))
        tmp.replace(self.file)

    def start(self, options, resume=False):
        with self.lock:
            if self.rec.get('active'):
                raise ValueError('Đang thu thập.')
            if resume:
                if not self.rec:
                    raise ValueError('Chưa có lượt thu thập.')
            else:
                slug = group(options['url'])
                limit = int(options['limit'])
                if not 1 <= limit <= 100:
                    raise ValueError('Giới hạn từ 1 đến 100 bài.')
                comments = options['comments'] is True
                survey=options.get('survey','normal')
                if survey not in ('normal','demand','discover'):
                    raise ValueError('Chế độ không hợp lệ.')
                keywords = options.get('keywords','').strip() if survey=='demand' or (survey=='normal' and options.get('priceOnly')) else ''
                if survey=='demand' and not catalog(keywords):
                    raise ValueError('Nhập tên cá cần khảo sát.')
                if survey=='normal' and options.get('priceOnly') and (not terms(keywords) or len(keywords)>400):
                    raise ValueError('Nhập tên cá hoặc tên gọi khác, tối đa 400 ký tự.')
                self.output = self.base / uuid.uuid4().hex / slug / ('comments' if comments else 'posts')
                self.rec = dict(key=self.output.relative_to(self.base.parent).as_posix(),
                                options=dict(url=f'https://www.facebook.com/groups/{slug}/',
                                             survey=survey,keywords=keywords,priceOnly=survey=="normal" and bool(keywords),limit=limit, comments=comments, mode='saved'))
            self.rec.update(active=True, token=uuid.uuid4().hex, message='Đang tải nhóm…')
            self.save()

    def finish(self, message):
        with self.lock:
            self.rec.update(active=False, message=message)
            self.save()

    def stop(self):
        with self.lock:
            if self.rec.get('active'):
                self.finish('Đã dừng')

    def rows(self):
        path = self.output / 'posts.json' if self.output else None
        return json.loads(path.read_text()) if path and path.exists() else []

    def state(self):
        with self.lock:
            rows = self.rows()
            return dict(rejected=len(self.rec.get('rejected',[])), active=self.rec.get('active', False), key=self.rec.get('key') if rows else None,
                        options=self.rec.get('options'), message=self.rec.get('message','Sẵn sàng'),
                        rows=rows, downloads=bool(rows) and not self.rec['active'])

    def poll(self):
        with self.lock:
            if not self.rec.get('active'):
                return {}
            if 'excluded' not in self.rec:
                self.rec['excluded'] = []
                if (self.output / 'checkpoint.sqlite').exists():
                    store = Store(self.output)
                    self.rec['excluded'] = list(store.excluded)
                    store.db.close()
            return dict(excluded=self.rec['excluded']+self.rec.get('rejected',[]), **self.rec['options'], token=self.rec['token'], seen=[p['id'] for p in self.rows()])

    def batch(self, body):
        with self.lock:
            if not self.rec.get('active') or body['token'] != self.rec['token']:
                raise ValueError('Lượt đã dừng.')
            opts = self.rec['options']
            rows = body.get('rows', [])
            if rows:
                rejected = self.rec.setdefault('rejected',[])
                store = Store(self.output)
                changed = False
                try:
                    for row in rows:
                        if len(store.ids - store.excluded) >= opts['limit']:
                            break
                        pid = row['id']
                        if not isinstance(pid,str) or not pid.isascii() or not pid.isdecimal():
                            raise ValueError('ID không hợp lệ.')
                        if pid in store.ids or pid in rejected:
                            continue
                        if opts.get('survey') in ('demand','discover'):
                            if not opts['comments']:
                                row['comments']=None
                            if not prepare(row,opts['keywords'],opts['survey']=='discover'):
                                rejected.append(pid)
                                continue
                        elif opts.get('priceOnly'):
                            offers = quotes(row,opts['keywords'],opts['comments'])
                            if not offers:
                                rejected.append(pid)
                                continue
                            row.update(offers=offers, evidence=[o['Dòng ghi giá'] for o in offers],
                                       product=', '.join(dict.fromkeys(o['Dòng'] for o in offers)))
                        row.update(source=opts['url'], url=opts['url']+'posts/'+pid+'/')
                        if not opts['comments']:
                            row.update(comments=None, observed_commenters=None)
                        store.add(row)
                        changed = True
                    if changed:
                        store.export()
                    self.save()
                finally:
                    store.db.close()
            n = len(self.rows())
            if n >= opts['limit']:
                self.finish('Đã thu đủ số bài')
            elif len(self.rec.get('rejected',[])) >= 500:
                self.finish('Đã bỏ qua 500 bài. Thử thêm tên gọi khác hoặc đổi nhóm.')
            elif body.get('done'):
                self.finish(body.get('message') or 'Đã hết bài có thể đọc')
            else:
                self.rec['message'] = body.get('message') or f'Đã lưu {n} bài'
