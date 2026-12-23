"""Install the paired Mac mini worker at user login, independent of the UI."""
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import time
from xml.etree import ElementTree as ET

from aquaintel import bridge, sync


def install(base, home, python, launch=True):
    mini = base/'mini'
    existing = mini/'cert.pem'
    pair = base/'pair'
    if existing.is_file() and existing.read_bytes() != (pair/'cert.pem').read_bytes():
        raise ValueError('Mac mini đã ghép với bộ khác. Giữ nguyên dữ liệu hiện tại.')
    if not existing.exists():
        shutil.copytree(pair, mini, dirs_exist_ok=True)
    bridge.prepare(mini,(pair/'peer').read_text().strip())
    default = home/'Projects/personal/aquastudio/dashboard/data'
    pointer = base/'database-path'
    if pointer.is_file():
        root = Path(pointer.read_text())
        if not root.is_dir():
            raise ValueError('Không tìm thấy thư mục dữ liệu đã cài.')
    else:
        options = {default} if default.is_dir() else set()
        for parent in ('Projects','Developer','Documents','Desktop'):
            path=home/parent
            for pattern in ('dashboard','aquastudio/dashboard','*/aquastudio/dashboard'):
                for project in path.glob(pattern):
                    if (project/'aquaintel/ui.py').is_file() and (project/'data').is_dir():
                        options.add(project/'data')
        if len(options)>1:
            raise ValueError('Có nhiều thư mục dữ liệu AquaIntel. Chưa thay đổi kho nào.')
        root = next(iter(options),default)
    sync.configure(root,dict(role='hub'))
    pointer.write_text(str(root))
    name='com.aquastudio.aquaintel.hub'
    agents=home/'Library/LaunchAgents'
    agents.mkdir(exist_ok=True,parents=True)
    plist=agents/(name+'.plist')
    spec=dict(Label=name,ProgramArguments=[str(python),'-m','aquaintel.bridge',str(mini),str(root)],
              WorkingDirectory=str(base),RunAtLoad=True,KeepAlive=True,ThrottleInterval=15,
              StandardErrorPath=str(base/'hub.log'),StandardOutPath=str(base/'hub.log'))
    tmp=plist.with_suffix('.tmp')
    tmp.write_bytes(plistlib.dumps(spec))
    tmp.replace(plist)
    if launch:
        domain='gui/'+str(os.getuid())
        ctl='/bin/launchctl'
        subprocess.run([ctl,'bootout',domain+'/'+name],capture_output=True)
        subprocess.run([ctl,'enable',domain+'/'+name],check=True)
        subprocess.run([ctl,'bootstrap',domain,str(plist)],check=True)
        time.sleep(3)
        state=subprocess.check_output([ctl,'print',domain+'/'+name],text=True)
        if 'state = running' not in state:
            raise RuntimeError('Không chạy được AquaIntel Hub. Xem '+str(base/'hub.log'))
    return root


if __name__=='__main__':
    os.umask(0o077)
    root=install(Path(__file__).resolve().parent,Path.home(),sys.executable)
    print('Đã bật trung tâm AquaIntel. Tự kết nối khi máy con online.')
    print('Kho dữ liệu:',root)
