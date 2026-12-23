"""Import the compact Facebook feed captured by the integrated browser."""
from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path


def number(value: object) -> int | None:
    if value is None:
        return None
    if not re.fullmatch(r'[0-9]+', str(value)):
        raise ValueError('Chỉ số tương tác phải là số nguyên không âm')
    return int(str(value))


def normalize(row: dict, source: str) -> dict:
    if not isinstance(row, dict) or not re.fullmatch('[0-9]+', str(row.get('id'))):
        raise ValueError('ID bài không hợp lệ')
    pid = str(row['id'])
    text = row.get('text')
    if text is not None and not isinstance(text, str):
        raise ValueError('Nội dung bài không hợp lệ')
    for key in ('comments', 'images'):
        values = row.get(key, [])
        if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
            raise ValueError(f'{key} phải là danh sách chuỗi')
    comments = [dict(id=None, post_id=pid, parent_comment_id=None, text=c,
                     published_at=None, reactions=None)
                for c in row.get('comments', []) if c.strip()]
    return dict(id=pid, source=source, url=f'{source}posts/{pid}/',
                text=text or None, images=row.get('images', []),
                published_at=row.get('published_at'), collected_at=row.get('collected_at'),
                reactions=number(row.get('r')), comment_count=number(row.get('c')),
                shares=number(row.get('s')), observed_commenters=number(row.get('u')),
                comments=comments if 'comments' in row else None,
                truncated=True if text and re.search(r'(xem thêm|see more)\s*$', text, re.I) else None)


def load_feed(path: Path, slug: str) -> tuple[str, list[dict]]:
    raw = path.read_bytes()
    rows = json.loads(raw.decode('utf-8-sig'))
    if not isinstance(rows, list) or not rows:
        raise ValueError('Cần danh sách bài dạng feed.json')
    source = f'https://www.facebook.com/groups/{slug}/'
    posts = {}
    for index, row in enumerate(rows, 1):
        try:
            post = normalize(row, source)
            if posts.setdefault(post['id'], post) != post:
                raise ValueError('Hai phiên bản cùng ID trong một lần nhập')
        except ValueError as exc:
            raise ValueError(f'Bài thứ {index}: {exc}') from exc
    return hashlib.sha256(raw).hexdigest(), list(posts.values())
