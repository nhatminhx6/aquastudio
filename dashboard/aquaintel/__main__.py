import argparse
import asyncio
import csv
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from .importer import load_feed
from .refine import refine
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ('id', 'url', 'source', 'published_at', 'collected_at', 'text', 'images',
          'reactions', 'comment_count', 'shares', 'comments', 'observed_commenters', 'truncated', 'offers', 'signals', 'facts', 'raw_text')


def group(value: str) -> str:
    u = urlsplit(value)
    match = re.fullmatch(r'/groups/([A-Za-z0-9_.-]+)/?', u.path)
    if (u.scheme != 'https' or u.netloc not in {'facebook.com', 'www.facebook.com', 'm.facebook.com'}
            or not match or match[1] in {'.', '..'}):
        raise argparse.ArgumentTypeError('Cần URL HTTPS trang chính của nhóm Facebook')
    return match[1]


def cell(value: object) -> object:
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
        return "'" + value
    return value


class Store:
    def __init__(self, folder: Path):
        folder.mkdir(parents=True, exist_ok=True)
        self.folder = folder
        self.db = sqlite3.connect(folder / 'checkpoint.sqlite')
        self.db.execute('CREATE TABLE IF NOT EXISTS posts(id TEXT PRIMARY KEY, payload TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS excluded(id TEXT PRIMARY KEY)')
        self.excluded = {r[0] for r in self.db.execute('SELECT id FROM excluded')}
        self.ids = {r[0] for r in self.db.execute('SELECT id FROM posts')}

    def add(self, post: dict) -> None:
        post = refine(post)
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO posts VALUES (?,?)',
                            (post['id'], json.dumps(post, ensure_ascii=False)))
        self.ids.add(post['id'])

    def refresh(self, post: dict) -> None:
        """Take new text and comments of a known post. Its first dates stay the closest ones."""
        post = refine(post)
        row = self.db.execute('SELECT payload FROM posts WHERE id=?', (post['id'],)).fetchone()
        old = json.loads(row[0])
        if not post.get('text'):
            post.pop('facts', None)     # They describe an empty text, not the saved one.
        merged = {**old, **{k: v for k, v in post.items() if v is not None}}
        if post.get('text') and post['text'] != old.get('text') and not post.get('raw_text'):
            merged.pop('raw_text', None)     # It belonged to the earlier wording.
        for key in ('collected_at', 'published_at', 'published_precision'):
            if old.get('published_at') or key == 'collected_at':
                merged[key] = old.get(key)
        if post.get('comments') is not None:
            known = {(c.get('id') or c.get('text')): c for c in old.get('comments') or []}
            merged['comments'] = list({**{(c.get('id') or c.get('text')): c for c in post['comments']}, **known}.values())
        if merged != old:
            with self.db:
                self.db.execute('UPDATE posts SET payload=? WHERE id=?', (json.dumps(merged, ensure_ascii=False), post['id']))

    def export(self) -> None:
        rows = [json.loads(r[0]) for r in self.db.execute('SELECT payload FROM posts WHERE id NOT IN (SELECT id FROM excluded) ORDER BY rowid')]
        missing = {k: sum(r.get(k) in (None, '', []) for r in rows) for k in FIELDS}
        stats = dict(posts=len(rows), comments=sum(len(r.get('comments') or []) for r in rows),
                     empty_or_unobserved=missing)
        for name, data in [('posts.json', rows), ('stats.json', stats)]:
            tmp = self.folder / (name + '.tmp')
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
            tmp.replace(self.folder / name)
        tmp = self.folder / 'posts.csv.tmp'
        with tmp.open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(FIELDS)
            writer.writerows([cell(r.get(k)) for k in FIELDS] for r in rows)
        tmp.replace(self.folder / 'posts.csv')
        print(json.dumps(stats), self.folder, flush=True)


async def run(args: argparse.Namespace) -> int:
    store = dupes = None
    config = vars(args).copy()
    if args.cmd == 'collect':
        folder = Path(config.pop('output')) / args.url / ('comments' if args.comments else 'posts')
        if args.public:
            folder = folder / 'public'
        store = Store(folder)
        data = ROOT / 'data'
        if folder.resolve().is_relative_to(data):
            from .dupes import opened
            dupes = opened(data)
        config['seen'] = sorted(store.ids)
        if len(store.ids) >= args.limit:
            store.export()
            store.db.close()
            if dupes:
                dupes.close()
            return 0
    proc = None
    try:
        proc = await asyncio.create_subprocess_exec(
            'node', str(ROOT / 'aquaintel/browser.cjs'), json.dumps(config),
            stdout=asyncio.subprocess.PIPE, limit=16 * 1024 * 1024)
        assert proc.stdout
        async for line in proc.stdout:
            if store:
                post = refine(json.loads(line))
                if dupes and post['id'] not in store.ids:
                    if dupes.twin(post):
                        continue
                    dupes.add(folder.resolve().relative_to(data).as_posix(), post)
                store.add(post)
                print(f'{len(store.ids)}/{args.limit} bài | {len(post["images"])} ảnh | '
                      f'{len(post["comments"] or [])} bình luận', flush=True)
        return await proc.wait()
    finally:
        if store:
            store.export()
            store.db.close()
        if dupes:
            dupes.close()
        if proc and proc.returncode is None:
            try:
                proc.terminate()
                await asyncio.wait_for(proc.wait(), 8)
            except ProcessLookupError:
                pass
            except TimeoutError:
                proc.kill()
                await proc.wait()


def main() -> int:
    os.umask(0o077)
    cli = argparse.ArgumentParser()
    commands = cli.add_subparsers(dest='cmd', required=True)
    commands.add_parser('login')
    feed = commands.add_parser('import-feed', help='Nhập feed.json ngoại tuyến theo từng bản lưu')
    feed.add_argument('--input', type=Path, required=True)
    feed.add_argument('--url', type=group, required=True)
    feed.add_argument('--output', type=Path, default=Path('data'))
    collect = commands.add_parser('collect')
    collect.add_argument('--url', type=group, required=True)
    collect.add_argument('--output', default='./data')
    mode = collect.add_mutually_exclusive_group()
    mode.add_argument('--public', action='store_true', help='Phiên khách, không dùng hồ sơ đã đăng nhập')
    mode.add_argument('--login', action='store_true', help='Đợi đăng nhập trong cùng cửa sổ trước khi thu thập')
    collect.add_argument('--comments', action='store_true')
    collect.add_argument('--limit', type=int, default=100)
    collect.add_argument('--comment-limit', type=int, default=50)
    args = cli.parse_args()
    if args.cmd == 'collect' and not (1 <= args.limit <= 100 and 1 <= args.comment_limit <= 500):
        cli.error('Giới hạn 1–100 bài, 1–500 bình luận/bài')
    try:
        if args.cmd == 'import-feed':
            digest, posts = load_feed(args.input, args.url)
            folder = args.output / args.url / 'imports' / digest
            if args.input.resolve().parent == folder.resolve():
                raise ValueError('Tách thư mục đầu vào và đầu ra')
            store = Store(folder)
            try:
                for post in posts:
                    store.add(post)
                store.export()
            finally:
                store.db.close()
            return 0
        return asyncio.run(run(args))
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, sqlite3.Error) as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
