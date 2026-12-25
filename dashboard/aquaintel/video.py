"""Saved video edits. Only paths and settings are stored, never the footage."""
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import json
import sqlite3

MAX_BODY = 262144
LOOK = {**dict.fromkeys(('light', 'contrast', 'highlights', 'shadows', 'warmth', 'vivid', 'water'), -1),
        **dict.fromkeys(('auto', 'fish', 'plant', 'clarity', 'smooth', 'glow', 'vignette', 'mix'), 0)}
CAPTION = dict(name=60, size=40, price=40, contact=60)


def number(value, low, high):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError('Thông số video không hợp lệ.')
    return value


def choice(value, options):
    if value not in options:
        raise ValueError('Lựa chọn video không hợp lệ.')
    return value


def file_path(value, optional=False):
    if optional and value == '':
        return value
    if not isinstance(value, str) or not value.startswith('/') or len(value) > 1024:
        raise ValueError('Đường dẫn file không hợp lệ.')
    return value


def validate(data: dict) -> dict:
    clips = data['clips']
    if not isinstance(clips, list) or len(clips) > 40:
        raise ValueError('Mỗi dự án tối đa 40 clip.')
    result = []
    for clip in clips:
        start = number(clip['start'], 0, 86400)
        end = number(clip['end'], 0, 86400)
        if end - start < .099:
            raise ValueError('Mỗi clip phải dài ít nhất 0,1 giây.')
        if type(clip['muted']) is not bool:
            raise ValueError('Thông số video không hợp lệ.')
        result.append(dict(path=file_path(clip['path']), start=start, end=end,
                           speed=number(clip['speed'], .5, 2), muted=clip['muted'],
                           look={k: number(clip['look'][k], low, 1) for k, low in LOOK.items()}))
    caption = {}
    for key, limit in CAPTION.items():
        text = data['caption'][key]
        if not isinstance(text, str) or len(text) > limit:
            raise ValueError('Chữ trên video quá dài.')
        caption[key] = text
    caption['style'] = choice(data['caption']['style'], ('card', 'plain', 'badge'))
    caption['position'] = choice(data['caption']['position'], ('bottom', 'top'))
    caption['logo'] = file_path(data['caption']['logo'], True)
    if type(data['watermark']) is not bool:
        raise ValueError('Thông số video không hợp lệ.')
    return dict(ratio=choice(data['ratio'], ('9:16', '1:1', '16:9')),
                fit=choice(data['fit'], ('fill', 'blur')), clips=result,
                caption=caption,
                music=dict(path=file_path(data['music']['path'], True),
                           volume=number(data['music']['volume'], 0, 1)),
                volume=number(data['volume'], 0, 1), watermark=data['watermark'])


def video(path: Path, request: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute('''CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, data TEXT,
            updated TEXT, removed INTEGER DEFAULT 0)''')
        action = request.get('action')
        if action == 'save':
            name = request['name']
            if not isinstance(name, str) or not name.strip() or len(name) > 80:
                raise ValueError('Tên dự án cần từ 1 đến 80 ký tự.')
            values = (name.strip(), json.dumps(validate(request['data']), ensure_ascii=False),
                      datetime.now(timezone.utc).isoformat())
            key = request.get('id')
            if key is None:
                key = db.execute('INSERT INTO projects(name,data,updated) VALUES(?,?,?)', values).lastrowid
            elif not db.execute('UPDATE projects SET name=?,data=?,updated=? WHERE id=? AND removed=0',
                                values + (key,)).rowcount:
                raise ValueError('Dự án không còn tồn tại.')
            return dict(id=key)
        if action == 'remove':
            if not db.execute('UPDATE projects SET removed=1 WHERE id=? AND removed=0', (request['id'],)).rowcount:
                raise ValueError('Dự án không còn tồn tại.')
        elif action != 'list':
            raise ValueError('Thao tác không hợp lệ.')
        return dict(projects=[dict(id=r['id'], name=r['name'], updated=r['updated'], data=json.loads(r['data']))
                              for r in db.execute('SELECT * FROM projects WHERE removed=0 ORDER BY updated DESC,id DESC')])
