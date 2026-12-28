import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from aquaintel.dupes import Dupes, repeats
from aquaintel.native import EmbeddedJob
from aquaintel.storage import erase_posts

TEXT = 'Hàng lại về lại là đồng giá 220/cháu sz 4-5-6 tuỳ ý chọn lựa thả ga'


def post(pid, text=TEXT, at='2026-12-27T04:36:47+00:00', images=(), **more):
    return dict(id=pid, text=text, published_at=at, images=['https://scontent.fbcdn.net/v/'+i for i in images], **more)


def copies(*rows, **options):
    return [(a['id'], b['id']) for a, b in repeats(rows, **options)]


class RuleTest(TestCase):
    def test_same_words_without_images(self):
        self.assertEqual(copies(post('2', at='2026-12-27T04:36:50+00:00'), post('1')), [('2', '1')])
        self.assertEqual(copies(post('1'), post('2', '🐟 '+TEXT.upper()+' !!!')), [('2', '1')])
        self.assertEqual(copies(post('1'), post('2', TEXT.replace('220', '250'))), [])
        self.assertEqual(copies(post('1', 'ib em'), post('2', 'ib em')), [])
        self.assertEqual(copies(post('1', truncated=True), post('2', truncated=True)), [])
        self.assertEqual(copies(post('1', at=None), post('2', at=None)), [])

    def test_images_decide(self):
        self.assertEqual(copies(post('1', images=['a.jpg?x=1', 'b.jpg']), post('2', images=['a.jpg?x=2'])), [('2', '1')])
        self.assertEqual(copies(post('1', images=['a.jpg']), post('2', images=['c.jpg'])), [])
        self.assertEqual(copies(post('1', images=['a.jpg']), post('2')), [])

    def test_a_day_later_is_a_new_post(self):
        late = post('2', at='2026-12-28T04:36:48+00:00')
        self.assertEqual(copies(post('1'), late), [])
        self.assertEqual(copies(post('1'), post('2'), keep={'2'}), [])


class ScanTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        patcher = patch('aquaintel.ui.BASE', self.root/'ui')
        patcher.start()
        self.addCleanup(patcher.stop)
        self.job = EmbeddedJob(self.root/'ui')
        self.heard = []
        self.job.on_rows = self.heard.extend

    def scan(self, slug, *rows):
        self.job.start(dict(url=f'https://www.facebook.com/groups/{slug}/', limit=50, comments=False))
        self.job.batch(dict(token=self.job.poll()['token'], rows=list(rows), done=True))
        return [r['id'] for r in self.job.rows()]

    def test_copy_in_another_group_is_not_saved(self):
        self.assertEqual(self.scan('a', post('1'), post('2')), ['1'])
        self.assertEqual(self.scan('b', post('3'), post('4', 'Bán lại hồ 60 còn mới cần ra đi')), ['4'])
        self.assertEqual([r['id'] for r in self.heard], ['1', '4'])
        # A later, less exact date does not let a skipped post in.
        self.assertEqual(self.scan('b', post('3', at='2026-12-29T00:00:00+00:00')), [])
        self.assertEqual(self.scan('a', post('1')), ['1'])

    def test_deleted_original_no_longer_blocks(self):
        self.scan('a', post('1'))
        self.assertEqual(self.scan('b', post('2')), [])
        erase_posts(self.root, self.job, ['1'])
        self.assertEqual(self.scan('b', post('2')), ['2'])

    def test_hunting_does_not_count_a_copy_as_new(self):
        self.scan('a', post('1'))
        self.job.schedule(dict(urls=['https://www.facebook.com/groups/b/'], minutes=3, hunt=True, limit=50, comments=False))
        self.job.batch(dict(token=self.job.poll()['token'], rows=[post('2'), post('3', 'Cần mua cá sọc ngựa số lượng lớn')]))
        self.assertEqual(([r['id'] for r in self.job.rows()], self.job.rec['fresh']), (['3'], ['3']))
        self.assertIn('2', self.job.poll()['seen'])

    def test_index_follows_the_archives(self):
        self.scan('a', post('1'))
        index = Dupes(self.root)
        self.addCleanup(index.close)
        self.assertEqual(index.twin(post('2')), '1')
        file = self.job.output/'posts.json'
        file.write_text(json.dumps([]))
        index.follow()
        self.assertIsNone(index.twin(post('2')))

    def test_a_broken_index_never_stops_collection(self):
        self.root.joinpath('dupes.sqlite').write_text('not a database at all, only text')
        self.assertEqual(self.scan('a', post('1'), post('2')), ['1', '2'])
