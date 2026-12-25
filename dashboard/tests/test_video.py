from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json
import threading

from aquaintel.ledger import ledger
from aquaintel.ui import Handler, ThreadingHTTPServer, HOST
from aquaintel.video import video

LOOK=dict(auto=.9,light=0,contrast=-.2,highlights=0,shadows=0,warmth=0,vivid=.3,fish=.5,water=-1,plant=0,
          clarity=.3,smooth=.3,glow=0,vignette=0,mix=1)
CLIP=dict(path='/Users/demo/cá.mov',start=0,end=2.5,speed=1,muted=False,look=LOOK)
DATA=dict(ratio='9:16',fit='fill',clips=[CLIP],
          caption=dict(name='Fila',size='4 cm',price='120k',contact='',style='card',position='bottom',logo=''),
          music=dict(path='',volume=.5),volume=1,watermark=True)


class TestVideo(TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path=Path(directory.name)/'video.sqlite'

    def test_save_update_remove(self):
        key=video(self.path,dict(action='save',name=' Cá mới ',data=DATA))['id']
        saved,=video(self.path,dict(action='list'))['projects']
        self.assertEqual((saved['id'],saved['name'],saved['data']),(key,'Cá mới',DATA))
        self.assertEqual(video(self.path,dict(action='save',id=key,name='Đổi',data=DATA|dict(clips=[])))['id'],key)
        self.assertEqual(video(self.path,dict(action='remove',id=key))['projects'],[])
        for action in ('save','remove'):
            with self.assertRaises(ValueError):
                video(self.path,dict(action=action,id=key,name='Đổi',data=DATA))

    def test_rejects_bad_settings(self):
        for part,change in [(None,dict(ratio='4:3')),(None,dict(volume=2)),(None,dict(volume=True)),(None,dict(watermark=1)),('look',dict(auto=-1)),
                            ('look',dict(light=float('nan'))),('caption',dict(name='x'*61)),('caption',dict(logo='logo.png')),
                            ('clip',dict(end=0)),('clip',dict(speed=9)),('clip',dict(path='../x')),('clip',dict(muted=1))]:
            data=deepcopy(DATA)
            (data if part is None else data['clips'][0] if part=='clip' else data['clips'][0]['look'] if part=='look' else data[part]).update(change)
            with self.assertRaises(ValueError,msg=change):
                video(self.path,dict(action='save',name='x',data=data))
        with self.assertRaises(ValueError):
            video(self.path,dict(action='save',name='x',data=DATA|dict(clips=[CLIP]*41)))

    def test_http(self):
        item=dict(action='create',kind='out',category='Cá',name='Cá Congo',unit='con',qty='1',price=1000,note='',day='2026-01-05')
        ledger(self.path.with_name('cashbook.sqlite'),item)
        with patch('aquaintel.ui.BASE',self.path.parent/'ui'), ThreadingHTTPServer((HOST,0),Handler) as server:
            server.secret='fixture'
            server.job=None
            threading.Thread(target=server.serve_forever,daemon=True).start()
            base=f'http://{HOST}:{server.server_port}'
            def post(path,body,origin=base):
                with urlopen(Request(base+path,json.dumps(body).encode(),{'Origin':origin,'Content-Type':'application/json'})) as resp:
                    return json.load(resp)
            try:
                for path,fragment in [('/','#video'),('/video.css','#videoStage'),('/video.js','openVideo')]:
                    with urlopen(base+path) as resp:
                        self.assertIn(fragment,resp.read().decode())
                long=DATA|dict(clips=[CLIP|dict(path='/'+'a'*900)]*40)
                key=post('/video',dict(action='save',name='Dài',data=long))['id']
                self.assertEqual(post('/video',dict(action='list'))['projects'][0]['id'],key)
                self.assertEqual(post('/video',dict(action='names')),['Cá Congo'])
                for path,body,origin in [('/ledger',dict(action='x'*9000),base),('/video',dict(action='list'),'http://evil.test')]:
                    with self.assertRaises(HTTPError):
                        post(path,body,origin)
            finally:
                server.shutdown()
