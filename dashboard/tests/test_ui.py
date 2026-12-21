import argparse
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from aquaintel.ui import command, Job
from aquaintel.__main__ import Store


class WebTest(unittest.TestCase):
    opts = dict(url='https://www.facebook.com/groups/demo/', limit=10, mode='public', comments=True)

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
