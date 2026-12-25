import json
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from aquaintel.native import EmbeddedJob, group_names


class NativeTest(TestCase):
    def test_restart(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)/'ui'
            job = EmbeddedJob(base)
            job.start(dict(url='https://www.facebook.com/groups/demo/', limit=2, comments=False))
            token = job.poll()['token']
            job.batch(dict(token=token, rows=[dict(id='1', text='fixture', comments=['hidden'])]*2))
            job = EmbeddedJob(base)
            self.assertFalse(job.poll())
            job.start({}, True)
            self.assertEqual(job.poll()['seen'], ['1'])
            with self.assertRaises(ValueError):
                job.batch(dict(token=token, rows=[]))
            job.batch(dict(token=job.poll()['token'], rows=[dict(id='2'),dict(id='3')]))
            self.assertFalse(job.poll())
            self.assertEqual(len(job.rows()),2)
            self.assertIsNone(job.rows()[0]['comments'])
            self.assertTrue(job.rows()[1]['url'].endswith('/posts/2/'))
            self.assertTrue((job.output/'posts.csv').exists())

    def test_group_names_from_the_page_title(self):
        with TemporaryDirectory() as tmp:
            job = EmbeddedJob(Path(tmp)/'ui')
            job.start(dict(url='https://www.facebook.com/groups/123/', limit=2, comments=False))
            for title, name in (('Facebook', None), (None, None), ('(3) Hội cá | Sài Gòn | Facebook', 'Hội cá | Sài Gòn'),
                                ('Facebook', 'Hội cá | Sài Gòn'), ('Tên mới | Facebook', 'Tên mới')):
                job.batch(dict(token=job.poll()['token'], rows=[], title=title))
                self.assertEqual(group_names(Path(tmp)).get('123'), name)

    def test_http(self):
        import threading
        from urllib.request import Request, urlopen
        from aquaintel.ui import ThreadingHTTPServer, Handler, HOST
        with TemporaryDirectory() as tmp, ThreadingHTTPServer((HOST,0),Handler) as server:
            server.job = EmbeddedJob(Path(tmp)/'ui')
            server.secret = 'fixture'
            base = f'http://{HOST}:{server.server_port}'
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                def call(path, data=None):
                    headers = {'Content-Type':'application/json','Origin':base}
                    if path=='native':
                        headers = {'Content-Type':'application/json','X-Aqua':'fixture'}
                    req = Request(base+'/'+path,None if data is None else json.dumps(data).encode(),headers)
                    with urlopen(req,timeout=3) as r:
                        return json.load(r)
                self.assertTrue(call('start',dict(url='https://www.facebook.com/groups/demo/',limit=2,comments=True))['active'])
                call('stop',{})
                self.assertEqual(call('native'),{})
                call('resume',{})
                call('native',dict(token=call('native')['token'],rows=[dict(id='34',text='fixture')],done=True))
                self.assertTrue(call('state')['downloads'])
                self.assertEqual(call('posts.json')[0]['id'],'34')
                urls = ['https://www.facebook.com/groups/a/', 'https://www.facebook.com/groups/b/']
                plan = call('schedule', dict(urls=urls, minutes=5, limit=3, comments=True))
                self.assertTrue(plan['schedule']['enabled'])
                first = call('native')
                self.assertEqual(first['url'], urls[0])
                second = call('native', dict(token=first['token'], done=True))
                self.assertEqual(second['url'], urls[1])
                self.assertFalse(call('stop', {})['schedule']['enabled'])
                self.assertEqual(call('native'), {})
            finally:
                server.shutdown()

    def test_erase(self):
        from unittest.mock import patch
        from aquaintel.storage import erase_posts
        with TemporaryDirectory() as tmp, patch('aquaintel.ui.BASE',Path(tmp)/'ui'):
            root = Path(tmp)
            job = EmbeddedJob(root/'ui')
            job.start(dict(url='https://www.facebook.com/groups/demo/',limit=3,comments=True))
            job.batch(dict(token=job.poll()['token'],rows=[dict(id='1',text='eraseMe'),dict(id='2')]))
            with self.assertRaises(ValueError):
                erase_posts(root,job,['1','999'])
            erase_posts(root,job,['1'])
            self.assertTrue(job.state()['active'])
            self.assertEqual([r['id'] for r in job.rows()],['2'])
            self.assertFalse(any(b'eraseMe' in f.read_bytes() for f in job.output.iterdir()))
            self.assertIn('1',job.poll()['excluded'])
            heard = []
            job.on_rows = heard.extend
            job.batch(dict(token=job.poll()['token'],rows=[dict(id='1',text='eraseMe'),dict(id='4')]))
            self.assertEqual(([r['id'] for r in job.rows()],[r['id'] for r in heard]),(['2','4'],['4']))
            erase_posts(root,job,['2','4'])
            self.assertEqual(job.rows(),[])
            job.batch(dict(token=job.poll()['token'],rows=[dict(id='5')]))
            self.assertEqual([r['id'] for r in job.rows()],['5'])

    def test_hunting_skips_erased(self):
        from unittest.mock import patch
        from aquaintel.storage import erase_posts
        with TemporaryDirectory() as tmp, patch('aquaintel.ui.BASE',Path(tmp)/'ui'):
            root = Path(tmp)
            job = EmbeddedJob(root/'ui')
            job.schedule(dict(urls=['https://www.facebook.com/groups/demo/'],minutes=3,hunt=True,limit=50,comments=True))
            job.batch(dict(token=job.poll()['token'],rows=[dict(id='1',text='rác'),dict(id='2',text='cá')]))
            erase_posts(root,job,['1'])
            job.batch(dict(token=job.poll()['token'],done=True))
            job.rec['schedule']['next_at'] = 0
            job.batch(dict(token=job.poll()['token'],rows=[dict(id='1',text='rác'),dict(id='3',text='mới')]))
            self.assertEqual([r['id'] for r in job.rows()],['2','3'])
            self.assertEqual(job.rec['fresh'],['3'])
            self.assertIn('1',job.poll()['seen'])
