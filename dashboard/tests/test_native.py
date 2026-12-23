import json
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from aquaintel.native import EmbeddedJob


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

    def test_exclude(self):
        from unittest.mock import patch
        from aquaintel.ui import exclude_posts
        with TemporaryDirectory() as tmp, patch('aquaintel.ui.BASE',Path(tmp)/'ui'):
            job = EmbeddedJob(Path(tmp)/'ui')
            job.start(dict(url='https://www.facebook.com/groups/demo/',limit=3,comments=True))
            key = job.rec['key']
            job.batch(dict(token=job.poll()['token'],rows=[dict(id='1',text='excludeMe')]))
            with self.assertRaises(ValueError):
                exclude_posts(job,key,['1'])
            job.batch(dict(token=job.poll()['token'],rows=[dict(id='2'),dict(id='3')]))
            with self.assertRaises(ValueError):
                exclude_posts(job,key,['1','999'])
            exclude_posts(job,key,['1','2'])
            self.assertEqual([r['id'] for r in job.rows()],['3'])
            self.assertNotIn('excludeMe',(job.output/'posts.csv').read_text())
            self.assertEqual(json.loads((job.output/'stats.json').read_text())['posts'],1)
            job=EmbeddedJob(Path(tmp)/'ui')
            job.start({},True)
            self.assertEqual(set(job.poll()['excluded']),{'1','2'})
            job.batch(dict(token=job.poll()['token'],rows=[dict(id='1'),dict(id='4'),dict(id='5')]))
            self.assertEqual([r['id'] for r in job.rows()],['3','4','5'])
            exclude_posts(job,key,['3'])
            self.assertEqual(len(job.rows()),2)
