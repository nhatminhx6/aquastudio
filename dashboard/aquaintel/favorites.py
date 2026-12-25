"""Starred post IDs, newest last. The app and the SSH sync process both write this file."""
import fcntl
import json


def read(root):
    path = root/'favorites.json'
    return json.loads(path.read_text()) if path.exists() else []


def change(root, pid, on):
    if not isinstance(pid, str) or not 0 < len(pid) <= 200 or type(on) is not bool:
        raise ValueError('Bài yêu thích không hợp lệ.')
    with open(root/'favorites.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        ids = [i for i in read(root) if i != pid] + [pid] * on
        path = root/'favorites.json'
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps(ids))
        tmp.replace(path)
    return ids
