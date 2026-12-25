from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from aquaintel.native import EmbeddedJob
from aquaintel.seek import FIRST, fits, lookup, racks, seek

WORDS = FIRST[0]


def ago(days):
    return (datetime.now(timezone.utc)-timedelta(days=days)).isoformat()


def post(ident, text, days=0.5):
    return dict(id=ident, text=text, url='https://www.facebook.com/'+ident, published_at=ago(days))


class Seek(TestCase):
    def test_tiers_in_the_request(self):
        for words in ('dàn hồ 2,3 tần', 'dàn hồ 2 tầng, 3 tầng', 'kệ hồ 2-3 tầng', 'dan ho hai tang, ba tang'):
            self.assertEqual(racks(words), {2, 3}, words)
        self.assertEqual(racks('lọc thùng'), set())

    def test_racks(self):
        for text, fit in [('Dọn nhà nên cần ra đi bộ hồ 3 tầng cả bộ 4tr5 Bình Tân', 'exact'), ('Kệ 2 lần có kệ lọc trên. 250k', 'exact'),
                          ('E cần tl mấy dàn hồ ai ưng qua xem', 'ask'), ('Chân kệ hồ cá em nhận làm theo mọi mẫu', 'make'),
                          ('Tìm kệ 3 tầng cho hồ 1m thanh lý rẻ nha mấy bác', None), ('Thanh lý khay 3 tầng 65x42x16 200', None), ('Ly thánh Baki 3 tầng', None),
                          ('Thanh lý dàn hồ 5 tầng', None), ('2 con 2 Tặng hồ 543 qua bắt ạ', None), ('Đã bán kệ hồ 3 tầng', None),
                          ('Cần tìm bạn dọn vệ sinh 2 dàn hồ 2m', None), ('Phòng này kê đc bao nhiêu giàn hồ 3 tầng nhỉ', None)]:
            self.assertEqual(fits(text, WORDS), fit, text)

    def test_other_things_use_the_plain_words(self):
        self.assertEqual(fits('Thanh lý lọc thùng Atman 500k', 'lọc thùng'), 'exact')
        self.assertIsNone(fits('Cần mua lọc thùng cũ', 'lọc thùng'))

    def test_days_place_and_details(self):
        rows = [post('1', 'Thanh lý kệ hồ 3 tầng 1m2x50x40 giá 3tr700 Bình Tân'), post('2', 'Thanh lý kệ hồ 2 tầng Hà Nội', 2), post('3', 'Thanh lý kệ hồ 2 tầng', 6)]
        self.assertEqual([p['id'] for p in lookup(rows, WORDS, 7)], ['1', '2', '3'])
        self.assertEqual([p['id'] for p in lookup(rows, WORDS, 3)], ['1', '2'])
        first, last = lookup(rows, WORDS, 7, 'Sài Gòn')
        self.assertEqual((first['prices'], first['sizes'], last['id']), (['3tr700'], ['1m2x50x40'], '3'))

    def test_saved_wants(self):
        with TemporaryDirectory() as tmp:
            path, rows = Path(tmp)/'seek.sqlite', lambda: [post('1', 'Thanh lý kệ hồ 3 tầng')]
            state = seek(path, {}, rows)
            self.assertEqual((state['wants'][0]['words'], len(state['posts'])), (WORDS, 1))
            state = seek(path, dict(action='save', words='lọc thùng', days=3, zone='Hà Nội'), rows)
            self.assertEqual((state['current'], state['posts']), (2, []))
            self.assertEqual(seek(path, dict(action='mark', post='1', state='skip', id=1), rows)['posts'][0]['state'], 'skip')
            for body in (dict(action='save', words='', days=3), dict(action='save', words='lọc thùng', days=99), dict(action='save', words='lọc thùng', days=3, zone='x'),
                         dict(action='mark', post='1', state='x'), dict(action='x')):
                self.assertRaises(ValueError, seek, path, body, rows)
            seek(path, dict(action='delete', id=1), rows)
            self.assertEqual(seek(path, dict(action='delete', id=2), rows)['wants'], [])
            self.assertEqual(seek(path, {}, rows)['wants'], [])


class Sweep(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.job = EmbeddedJob(Path(tmp.name)/'ui')
        self.urls = ['https://www.facebook.com/groups/a/', 'https://www.facebook.com/groups/b/']

    def read(self, rows=(), **more):
        self.job.batch(dict(token=self.job.poll()['token'], rows=[dict(id=i, text='x', published_at=ago(d)) for i, d in rows], **more))

    def test_reads_past_known_posts_until_the_days_are_covered(self):
        job = self.job
        job.sweep(self.urls[:1], 7)
        self.assertIn('CHRONOLOGICAL', job.poll()['url'])
        self.read([(str(i), 5) for i in range(1, 130)])
        self.assertTrue(job.state()['active'])
        self.assertEqual(job.state()['options']['limit'], 100)
        self.read([(str(i), 8) for i in range(200, 205)])
        state = job.state()
        self.assertEqual((state['active'], state['schedule']['enabled'], state['message']), (False, False, 'Đã quét xong 7 ngày'))
        self.assertEqual(job.poll(), {})
        job.sweep(self.urls[:1], 7)
        self.read([(str(i), 5) for i in range(1, 30)])
        self.assertTrue(job.state()['active'])      # Known posts do not end a sweep.

    def test_running_schedule_waits_and_returns(self):
        for stop in (False, True):
            job = self.job
            job.schedule(dict(urls=self.urls, minutes=60, limit=50, comments=True, replace=True))
            job.sweep(self.urls, 3)
            self.assertNotIn('before', job.state()['schedule'])
            if stop:
                job.stop()
            else:
                self.read(done=True)
                self.assertEqual(job.state()['schedule']['days'], 3)
                self.read(done=True)
            plan = job.state()['schedule']
            self.assertTrue(plan['enabled'])
            self.assertNotIn('days', plan)
            self.assertEqual(job.poll(), {})
            with patch('aquaintel.native.time.time', return_value=plan['next_at']+1):
                task = job.poll()
            self.assertEqual((task['url'], task['limit'], task['comments']), (self.urls[0], 50, True))

    def test_invalid(self):
        self.assertRaises(ValueError, self.job.sweep, self.urls, 0)
        self.assertRaises(ValueError, self.job.sweep, [], 7)
        self.job.start(dict(url=self.urls[0], limit=10, comments=True))
        self.assertRaises(ValueError, self.job.sweep, self.urls, 7)
