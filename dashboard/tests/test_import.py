import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class TestFeed(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dest = self.root / 'demo' / 'imports'

    def ingest(self, rows, status=0):
        src = self.root / 'feed.json'
        src.write_text(json.dumps(rows), encoding='utf8')
        cmd = [sys.executable, '-m', 'aquaintel', 'import-feed', '--input', str(src),
               '--url', 'https://www.facebook.com/groups/demo', '--output', str(self.root)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stderr)

    def test_repeat_and_price_change(self):
        row = dict(id='123', text='Fila 60k\nXem thêm', comments=['', 'Giá?', 'Giá?'],
                   r='0', c='4', u=2, images=['https://example.org/photo'])
        self.ingest([row, row])
        self.ingest([row, row])
        folder, = self.dest.iterdir()
        old, = json.loads((folder / 'posts.json').read_text())
        self.assertTrue(old['truncated'])
        self.assertIsNone(old['published_at'])
        self.assertIsNone(old['shares'])
        self.assertEqual(old['reactions'], 0)
        self.assertEqual(old['observed_commenters'], 2)
        self.assertEqual(len(old['comments']), 2)
        with (folder / 'posts.csv').open(encoding='utf-8-sig', newline='') as stream:
            csvrow, = csv.DictReader(stream)
            self.assertEqual(csvrow['text'], old['text'])
            self.assertEqual(json.loads(csvrow['comments']), old['comments'])
        self.ingest([{**row, 'text': 'Fila 80k'}])
        texts = {json.loads(f.read_text())[0]['text'] for f in self.dest.glob('*/posts.json')}
        self.assertEqual(texts, {row['text'], 'Fila 80k'})

    def test_invalid_input_does_not_create_partial_snapshot(self):
        for bad in [{}, {'id': '2', 'comments': 'abc'}, {'id': '1', 'text': 'đổi giá'}]:
            self.ingest([{'id': '1'}, bad], status=1)
        self.assertFalse(self.dest.exists())
