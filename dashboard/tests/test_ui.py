import argparse
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from aquaintel.ui import command, Job, Handler, ICON_ASSETS
from aquaintel.__main__ import Store


class WebTest(unittest.TestCase):
    opts = dict(url='https://www.facebook.com/groups/demo/', limit=10, mode='public', comments=True)

    def test_icon_assets(self):
        import json
        root = Path(__file__).resolve().parents[1] / 'aquaintel'
        handler = Mock()
        handler.valid.return_value = True
        for path, mime in ICON_ASSETS.items():
            handler.path = path
            Handler.do_GET(handler)
            handler.reply.assert_called_with((root / 'icons' / path[1:]).read_bytes(), mime)
        manifest = json.loads((root / 'icons' / 'site.webmanifest').read_text())
        self.assertEqual(manifest['name'], 'AquaIntel')
        for icon in manifest['icons']:
            self.assertEqual(ICON_ASSETS[icon['src']], icon['type'])

    def test_flags(self):
        cmd, path = command(self.opts, Path('output'))
        self.assertEqual(path, Path('output/demo/comments/public'))
        self.assertIn('--public', cmd)
        self.assertIn('--comments', cmd)
        with self.assertRaises(argparse.ArgumentTypeError):
            command(dict(self.opts, url='https://example.org'), Path('.'))
        with self.assertRaises(ValueError):
            command(dict(self.opts, limit=101), Path('.'))

    def test_run_resume(self):
        with tempfile.TemporaryDirectory() as tmp, patch('aquaintel.ui.BASE', Path(tmp)), \
                patch.dict(os.environ, CODEX_SANDBOX_NETWORK_DISABLED='1'):
            job = Job()
            with self.assertRaises(ValueError):
                job.start(self.opts)
            with patch('aquaintel.ui.subprocess.Popen') as popen, patch('aquaintel.ui.threading.Thread'), \
                    patch.dict(os.environ, CODEX_SANDBOX_NETWORK_DISABLED='0'):
                job.start(self.opts)
                first = job.output
                with self.assertRaises(ValueError):
                    job.start(self.opts)
                popen.return_value.poll.return_value = None
                job.stop()
                popen.return_value.send_signal.assert_called_once()
                job.proc = None
                store = Store(first)
                store.add(dict(id='123', text='Mẫu thử'))
                store.export()
                store.db.close()
                self.assertTrue(job.state()['downloads'])
                job.start({}, True)
                self.assertEqual(first, job.output)
                self.assertEqual(job.state()['rows'][0]['text'], 'Mẫu thử')
                job.proc = None
                job.start(self.opts)
                self.assertNotEqual(first, job.output)

class ArchiveTest(unittest.TestCase):
    def test_merge_comments_preserves_anonymous_repeats(self):
        from aquaintel.ui import merged_comments
        anonymous = dict(id=None,text='Xin giá')
        observed = [dict(comments=[anonymous,anonymous]),
                    dict(comments=[dict(id='1',text='Xin giá'),dict(id='2',text='Chốt')])]
        self.assertEqual(len(merged_comments(observed)),3)
        self.assertEqual(len(merged_comments([observed[0],observed[0]])),2)
        self.assertIsNone(merged_comments([dict(comments=None)]))

    def test_best_known_post_date(self):
        from aquaintel.ui import aggregate_rows
        with tempfile.TemporaryDirectory() as tmp, patch('aquaintel.ui.BASE', Path(tmp)/'ui'):
            def scan(key, day, **date):
                store = Store(Path(tmp)/'ui'/key/'demo'/'posts')
                store.add(dict(id='1', text='Congo', url='x', collected_at=f'2026-12-{day}T01:00:00+00:00', **date))
                store.export()
                store.db.close()
                return aggregate_rows()[0]
            hour = dict(published_at='2026-12-16T23:00:00+00:00', published_precision='hour')
            self.assertEqual(scan('a', 17, **hour)['published_at'], hour['published_at'])
            row = scan('b', 20, published_at='2026-12-17T01:00:00+00:00', published_precision='day')
            self.assertEqual((row['published_at'], row['published_precision']), (hour['published_at'], 'hour'))
            row = scan('c', 21, published_at='2026-12-16T23:12:00+00:00')
            self.assertEqual((row['published_at'], row['published_precision']), ('2026-12-16T23:12:00+00:00', None))
            self.assertEqual(row['seen_at'], '2026-12-17T01:00:00+00:00')

    def test_accumulated_data_updates_and_preserves_snapshots(self):
        import json
        from aquaintel.ui import aggregate_rows, aggregate_export
        from aquaintel.storage import erase_posts
        from aquaintel.native import EmbeddedJob
        with tempfile.TemporaryDirectory() as tmp, patch('aquaintel.ui.BASE', Path(tmp)/'ui'):
            root = Path(tmp)
            def snapshot(key, rows):
                folder = root/'ui'/key/'demo'/'comments'
                store = Store(folder)
                for row in rows:
                    store.add(dict(row, url='https://www.facebook.com/groups/demo/posts/'+row['id']+'/'))
                store.export()
                store.db.close()
                return folder
            offer = lambda name, price, line: {'Dòng':name,'Giá gốc':price,'Dòng ghi giá':line,'Nguồn':'Bài'}
            old = snapshot('old',[
                dict(id='1', text='Congo 80k', collected_at='2026-12-17T01:00:00Z',
                     reactions=9, comment_count=3, comments=[dict(id='a',text='Xin giá')],
                     offers=[offer('Congo','80k','Congo 80k')]),
                dict(id='2', text='Fila 150k', reactions=5),
                dict(id='3', text='Congo 80k\nFila 150k', collected_at='2026-12-17T01:00:00Z',
                     offers=[offer('Congo','80k','Congo 80k')]),
            ])
            new = snapshot('new',[
                dict(id='1', text='Congo 90k', collected_at='2026-12-21T01:00:00Z',
                     reactions=0, comment_count=None, comments=[dict(id='a',text='Xin giá'),dict(id='b',text='Chốt')]),
                dict(id='3', text='Congo 80k\nFila 150k', collected_at='2026-12-21T01:00:00Z',
                     offers=[offer('Fila','150k','Fila 150k')]),
                dict(id='4', text='Cần mua Congo', intent='Tìm mua'),
            ])
            rows = {row['id']: row for row in aggregate_rows()}
            self.assertEqual(set(rows), {'1','2','3','4'})
            self.assertEqual(rows['1']['reactions'],0)
            self.assertEqual(rows['1']['comment_count'],3)
            self.assertEqual(len(rows['1']['comments']),2)
            self.assertEqual(rows['1']['offers'][0]['Giá gốc'],'90k')
            self.assertEqual({o['Dòng'] for o in rows['3']['offers']},{'Congo','Fila'})
            self.assertEqual(rows['4']['intent'],'Tìm mua')
            self.assertEqual(len(json.loads(aggregate_export(list(rows.values()),'json'))),4)
            self.assertIn('Congo 90k',aggregate_export(list(rows.values()),'csv').decode('utf-8-sig'))
            self.assertEqual(rows['1']['seen_at'],'2026-12-17T01:00:00+00:00')
            self.assertEqual(rows['2']['seen_precision'],'day')
            self.assertIsNone(rows['1']['published_at'])
            handler = Mock()
            handler.valid.return_value = True
            handler.path = '/archive/rows/*'
            Handler.do_GET(handler)
            self.assertEqual(len(handler.reply.call_args.args[0]),4)
            erase_posts(root, EmbeddedJob(root/'ui'), ['1', '2'])
            self.assertEqual({r['id'] for r in aggregate_rows()},{'3','4'})
            for folder, left in ((old, 1), (new, 2)):
                self.assertEqual(len(json.loads((folder/'posts.json').read_text())),left)
                self.assertFalse(any('Congo 90k'.encode() in f.read_bytes() for f in folder.iterdir()))
            snapshot('future',[dict(id='1',text='Congo 95k'),dict(id='5',text='Cá neon')])
            self.assertEqual({r['id'] for r in aggregate_rows()},{'3','4','5'})
            erase_posts(root, EmbeddedJob(root/'ui'), ['3'])
            self.assertFalse(old.exists())

    def test_archive_evidence_matches_source_only(self):
        from aquaintel.ui import archives, archive_rows
        import json
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, patch('aquaintel.ui.BASE', Path(tmp)/'ui'):
            root = Path(tmp)
            source = root/'sample'
            source.mkdir()
            raw = source/'feed.json'
            raw.write_bytes(b'[]')
            folder = root/'demo'/'imports'/hashlib.sha256(raw.read_bytes()).hexdigest()
            folder.mkdir(parents=True)
            (folder/'posts.json').write_text(json.dumps([{'url':'example'}]))
            (folder/'posts.csv').touch()
            (source/'price_evidence.csv').write_text('Link,Dòng ghi giá\nexample,60k\n')
            self.assertEqual(list(archives().values()), [folder])
            self.assertEqual(archive_rows(folder)[0]['evidence'], ['60k'])
            raw.write_bytes(b'[{}]')
            self.assertEqual(archive_rows(folder)[0]['evidence'], [])
