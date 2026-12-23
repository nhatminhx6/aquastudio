"""Paired transport. Syncthing shares only a request/reply directory."""
import contextlib
import copy
import json
import os
from pathlib import Path
import re
import subprocess
import time
import uuid
from xml.etree import ElementTree as ET

from . import sync


def prepare(home, peer, local_test=None):
    tree = ET.parse(home/'config.xml')
    root = tree.getroot()
    me = root.find('device')
    me.set('name','AquaIntel')
    for child in root.findall('folder') + root.findall('device')[1:]:
        root.remove(child)
    other = copy.deepcopy(me)
    other.set('id',peer)
    other.set('name','AquaIntel Peer')
    root.append(other)
    box = home/'box'
    box.mkdir(mode=0o700,exist_ok=True)
    (box/'.stfolder').mkdir(exist_ok=True)
    folder = copy.deepcopy(root.find('defaults/folder'))
    folder.attrib.update(id='aquaintel-exchange',label='AquaIntel',path=str(box.resolve()),
                         fsWatcherDelayS='1',rescanIntervalS='10',maxConflicts='0')
    for dev in folder.findall('device'):
        folder.remove(dev)
    for dev in (me, other):
        ET.SubElement(folder,'device',id=dev.get('id'))
    root.insert(0,folder)
    root.find('gui').set('enabled','false')
    opts = root.find('options')
    for name in ('startBrowser','crashReportingEnabled','natEnabled'):
        opts.find(name).text='false'
    opts.find('urAccepted').text='-1'
    opts.find('autoUpgradeIntervalH').text='0'
    if local_test:
        port,remote = local_test
        for opt in ('globalAnnounceEnabled','localAnnounceEnabled','relaysEnabled'):
            opts.find(opt).text='false'
        opts.find('listenAddress').text=f'tcp://127.0.0.1:{port}'
        other.find('address').text=f'tcp://127.0.0.1:{remote}'
    tree.write(home/'config.tmp',encoding='utf-8')
    (home/'config.tmp').replace(home/'config.xml')


@contextlib.contextmanager
def transport(home):
    executable = home.parent/'syncthing-macos-universal-v2.2.0'/'syncthing'
    if not executable.is_file() or not (home/'key.pem').is_file():
        raise ValueError('Thiếu bộ ghép nối AquaIntel trên máy này.')
    proc = subprocess.Popen([str(executable),'serve','--home='+str(home),'--no-browser',
                             '--no-upgrade','--no-restart','--log-level=WARN'],
                            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
    try:
        yield proc
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def publish(path, value):
    tmp = path.parent.parent/(path.name+'.tmp')
    tmp.write_text(sync.encode(value),encoding='utf-8')
    tmp.replace(path)


def request(home, proc, body, timeout=150):
    box = home/'box'
    nonce = uuid.uuid4().hex
    path, reply = box/(nonce+'.req'), box/(nonce+'.res')
    publish(path,dict(expires=time.time()+timeout,body=body))
    try:
        deadline = time.monotonic()+timeout
        while time.monotonic()<deadline:
            if proc.poll() is not None:
                raise ValueError('Không khởi động được kết nối tự động.')
            if reply.is_file():
                result = json.loads(reply.read_text())
                if 'error' in result:
                    raise ValueError(result['error'])
                return result
            time.sleep(.35)
        raise ValueError('Chưa gặp Mac mini. Máy sẽ thử lại vào kỳ tiếp theo nếu đã bật tự động.')
    finally:
        path.unlink(missing_ok=True)


def answer(root, home):
    box = home/'box'
    for path in box.glob('*.req'):
        if not re.fullmatch('[a-f0-9]{32}',path.stem) or path.is_symlink():
            continue
        reply = path.with_suffix('.res')
        if reply.exists():
            continue
        try:
            message = json.loads(path.read_text())
            if message['expires'] < time.time():
                continue
            result = sync.exchange(root,message['body'])
        except FileNotFoundError:
            continue
        except (ValueError,KeyError,TypeError,OSError,sync.sqlite3.Error) as exc:
            result = dict(error=str(exc))
        publish(reply,result)
    for path in box.glob('*.res'):
        if not path.with_suffix('.req').exists() and time.time()-path.stat().st_mtime>300:
            path.unlink(missing_ok=True)


def client(root):
    home = root.parent/'.aquaintel'/'bridge'/'client'
    with transport(home) as proc:
        for path in (home/'box').glob('*.req'):
            path.unlink(missing_ok=True)
        sync.replicate(root,lambda msg:request(home,proc,msg))


def serve(home, root):
    import signal
    def stop(*_):
        raise SystemExit
    signal.signal(signal.SIGTERM,stop)
    with transport(home) as proc:
        while proc.poll() is None:
            answer(root,home)
            time.sleep(.5)
        raise RuntimeError('Kết nối Mac mini đã dừng.')


if __name__ == '__main__':
    import sys
    os.umask(0o077)
    serve(Path(sys.argv[1]),Path(sys.argv[2]))
