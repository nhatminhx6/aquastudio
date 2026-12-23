from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest
from aquaintel import sync, bridge
from aquaintel.ledger import ledger


class BridgeTest(unittest.TestCase):
    def test_real_peers(self):
        binary=sync.ROOT/'.aquaintel/bridge/syncthing-macos-universal-v2.2.0/syncthing'
        if not binary.exists():
            self.skipTest('Syncthing not installed')
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        (root/binary.parent.name).symlink_to(binary.parent)
        homes=[root/'client',root/'mini']
        ports=[]
        ids=[]
        for home in homes:
            subprocess.run([str(binary),'generate','--home='+str(home),'--no-port-probing'],check=True,stdout=subprocess.DEVNULL)
            ids.append(bridge.ET.parse(home/'config.xml').find('device').get('id'))
            with socket.socket() as s:
                s.bind(('127.0.0.1',0))
                ports.append(s.getsockname()[1])
        for i,home in enumerate(homes):
            bridge.prepare(home,ids[1-i],(ports[i],ports[1-i]))
        hub=root/'hubdata'
        local=root/'localdata'
        sync.configure(hub,{'role':'hub'})
        sync.configure(local,dict(role='client',host='test',path='/tmp',minutes=5))
        ledger(local/'cashbook.sqlite',dict(action='create',kind='out',category='Cá',name='Congo',
            unit='con',qty='10',price=80000,note='',day='2026-01-05'))
        with bridge.transport(homes[0]) as c,bridge.transport(homes[1]) as h:
            done=threading.Event()
            def loop():
                while not done.wait(.2) and h.poll() is None:
                    bridge.answer(hub,homes[1])
            t=threading.Thread(target=loop,daemon=True)
            t.start()
            try:
                sync.replicate(local,lambda msg:bridge.request(homes[0],c,msg,30))
                self.assertEqual(ledger(hub/'cashbook.sqlite',{'action':'list'})[0]['name'],'Congo')
            finally:
                done.set()
                t.join(5)
