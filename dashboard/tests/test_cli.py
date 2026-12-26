import argparse
import csv
import json
import tempfile
import unittest
from pathlib import Path
from aquaintel.__main__ import Store, group, cell


class TestCollector(unittest.TestCase):
    def test_groups(self):
        self.assertEqual(group('https://www.facebook.com/groups/demo/?ref=test'), 'demo')
        for url in ['https://facebook.com/groups/..','https://evil.facebook.com/groups/demo',
                    'https://facebook.com/groups/demo/posts/123']:
            with self.assertRaises(argparse.ArgumentTypeError):
                group(url)

    def test_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            db = Store(folder)
            post = dict(id='1',text='Mẫu,\nCá',comments=[dict(id='2')],images=[],shares=0)
            db.add(post)
            db.db.close()
            db = Store(folder)
            self.assertEqual(db.ids, {'1'})
            db.add(post)
            db.export()
            db.db.close()
            saved, = json.loads((folder/'posts.json').read_text())
            self.assertEqual(saved.pop('facts')['kind'], 'offer')
            self.assertEqual(saved, post)
            with (folder/'posts.csv').open(encoding='utf-8-sig') as f:
                self.assertEqual(list(csv.DictReader(f))[0]['text'], post['text'])
            self.assertEqual(json.loads((folder/'stats.json').read_text())['empty_or_unobserved']['shares'], 0)

    def test_csv(self):
        self.assertEqual(cell(' =1'), "' =1")
