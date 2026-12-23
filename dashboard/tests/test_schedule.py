from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from aquaintel.native import EmbeddedJob


class ScheduleTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / 'ui'
        self.job = EmbeddedJob(self.base)
        self.urls = [f'https://www.facebook.com/groups/Test{i}/' for i in range(10)]
        self.options = dict(urls=self.urls, minutes=60, limit=1, comments=False)

    def test_ten_groups_repeat_without_overlap(self):
        job = self.job
        job.schedule(self.options)
        paths = set()
        for i, url in enumerate(self.urls):
            task = job.poll()
            self.assertEqual(task['url'], url)
            self.assertFalse(task['seen'])
            self.assertEqual(len(job.state()['schedule']['results']), i)
            paths.add(job.output)
            with self.assertRaises(ValueError):
                job.schedule(self.options)
            if i == 3:
                job.batch(dict(token=task['token'], done=True, message='Lỗi tải nhóm'))
            else:
                job.batch(dict(token=task['token'], rows=[dict(id=str(i+1), text='fixture')]))
            with self.assertRaises(ValueError):
                job.batch(dict(token=task['token'], done=True))
        self.assertEqual(len(paths), 10)
        plan = job.state()['schedule']
        self.assertEqual(plan['results'][3], dict(count=0, message='Lỗi tải nhóm'))
        self.assertEqual(sum(r['count'] for r in plan['results']), 9)
        job = EmbeddedJob(self.base)
        with self.assertRaises(ValueError):
            job.start({}, True)
        with patch('aquaintel.native.time.time', return_value=plan['next_at']-1):
            self.assertEqual(job.poll(), {})
        with patch('aquaintel.native.time.time', return_value=plan['next_at']+86400):
            self.assertEqual(job.poll()['url'], self.urls[0])
            self.assertEqual(job.poll()['token'], job.poll()['token'])
            self.assertNotIn(job.output, paths)
            self.assertEqual(job.state()['schedule']['results'], [])
        self.assertEqual(sum((p/'posts.json').exists() for p in paths), 9)

    def test_resume_checkpoint_and_cancel(self):
        self.job.schedule(dict(self.options, limit=10))
        token = self.job.poll()['token']
        self.job.batch(dict(token=token, rows=[dict(id='12', text='fixture')]))
        job = EmbeddedJob(self.base)
        self.assertEqual(job.poll()['seen'], ['12'])
        self.assertNotEqual(job.poll()['token'], token)
        job.stop()
        self.assertFalse(EmbeddedJob(self.base).poll())
        self.assertEqual(len(job.rows()), 1)
        self.assertFalse(job.scheduled)

    def test_cancel_waiting(self):
        self.job.schedule(dict(self.options, urls=self.urls[:1]))
        self.job.batch(dict(token=self.job.poll()['token'], done=True))
        self.job.stop()
        with patch('aquaintel.native.time.time', return_value=10**11):
            self.assertFalse(EmbeddedJob(self.base).poll())

    def test_validate_whole_plan_before_start(self):
        for changes in [dict(minutes=0),dict(minutes=1.5),dict(urls=[]),
                        dict(urls=self.urls+['https://facebook.com/groups/11']),
                        dict(urls=self.urls[:2]+['https://m.facebook.com/groups/test0']),
                        dict(urls=self.urls[:2]+['https://other.com/groups/test'])]:
            with self.assertRaises(ValueError):
                self.job.schedule(dict(self.options, **changes))
            self.assertFalse(self.job.poll())

    def test_hunt_stops_at_known_posts(self):
        job, now = self.job, 1_800_000_000
        date = lambda days: datetime.fromtimestamp(now-days*86400, timezone.utc).isoformat()
        post = lambda i, days=0, **more: dict(id=str(i), text=f'bài {i}', published_at=date(days), comments=[], **more)
        plan = dict(urls=self.urls[:1], minutes=5, limit=100, comments=True, hunt=True, priceOnly=True)
        with self.assertRaises(ValueError):
            job.schedule(dict(plan, minutes=1))
        with patch('aquaintel.native.time.time', return_value=now):
            job.schedule(plan)
            task = job.poll()
            self.assertTrue(task['url'].endswith('/groups/Test0/?sorting_setting=CHRONOLOGICAL'))
            self.assertFalse(task['priceOnly'])
            # First run: an old pinned post does not stop it, five old ones in a row do.
            job.batch(dict(token=task['token'], rows=[post(1, 90), post(2), post(3, 1)]))
            self.assertEqual(job.poll()['seen'], ['1', '2', '3'])
            job.batch(dict(token=task['token'], rows=[post(i, 10) for i in range(4, 12)]))
            result = job.state()['schedule']['results'][0]
            self.assertEqual((result['count'], result['message']), (2, 'Có 2 bài mới'))
            self.assertEqual(len(job.rows()), 8)
            first = job.output
        with patch('aquaintel.native.time.time', return_value=now+400):
            job = EmbeddedJob(self.base)
            heard = []
            job.on_rows = heard.extend
            task = job.poll()
            self.assertEqual((task['seen'], job.output), ([], first))
            known = post(2, 0, collected_at='later')
            known.update(published_at=date(-1), comments=[dict(id='c', text='Em cần 2 fila')])
            job.batch(dict(token=task['token'], rows=[post(20), known, post(3), post(1), post(4), post(5), post(6)]))
            self.assertEqual(job.state()['schedule']['results'][0]['count'], 1)
            self.assertEqual([r['id'] for r in job.state()['rows']], ['20'])
            saved = {r['id']: r for r in job.rows()}
            self.assertEqual((len(saved), saved['2']['published_at'], len(saved['2']['comments'])), (9, date(0), 1))
            self.assertEqual(len(heard[1]['comments']), 1)
            self.assertTrue(job.state()['schedule']['hunt'])

    def test_replace_running_schedule(self):
        job = self.job
        plan = dict(urls=self.urls[:2], minutes=10, limit=100, comments=True)
        job.schedule(plan)
        old = job.poll()['token']
        with self.assertRaises(ValueError):
            job.schedule(dict(plan, hunt=True, minutes=5))
        with self.assertRaises(ValueError):
            job.schedule(dict(plan, hunt=True, minutes=1, replace=True))
        self.assertEqual(job.poll()['token'], old)
        job.schedule(dict(plan, hunt=True, minutes=5, replace=True))
        self.assertNotEqual(job.poll()['token'], old)
        self.assertTrue(job.state()['schedule']['hunt'])

    def test_hunt_leaves_when_the_top_post_is_known(self):
        now = 1_800_000_000
        at = lambda minutes: datetime.fromtimestamp(now-minutes*60, timezone.utc).isoformat()
        post = lambda i, minutes: dict(id=str(i), text=f'bài {i}', published_at=at(minutes), comments=[])
        with patch('aquaintel.native.time.time', side_effect=lambda: now), patch('aquaintel.native.random.uniform', return_value=1), \
                patch('aquaintel.native.time.localtime', return_value=type('T', (), dict(tm_hour=12))):
            job = self.job
            job.schedule(dict(urls=self.urls[:1], minutes=2, limit=100, comments=True, hunt=True))

            def visit(*rows, done=False):
                """One batch per post, as the page scrolls. Returns how many were read and how many were new."""
                nonlocal now
                token, read = job.poll()['token'], 0
                for row in rows:
                    job.batch(dict(token=token, rows=[row]))
                    read += 1
                    if not job.state()['active']:
                        break
                if job.state()['active'] and done:
                    job.batch(dict(token=token, done=True, message='Lỗi mạng'))
                self.assertFalse(job.state()['active'])
                now += 121
                return read, job.state()['schedule']['results'][0]['count']
            old = [post(i, 60+i) for i in range(10, 16)]
            # All new, so only the end of the page stops it. A cut-short visit is followed by a deep one.
            self.assertEqual(visit(*old, done=True), (6, 6))
            self.assertEqual(visit(*old), (5, 0))
            # From now on the top post is enough.
            self.assertEqual(visit(*old), (1, 0))
            self.assertEqual(visit(post(20, 1), *old), (2, 1))
            self.assertEqual(visit(post(20, 1), *old), (1, 0))
            # Round 5 is deep. It finds what a pinned post was hiding, and learns the pin.
            pin = post(20, 600)
            self.assertEqual(visit(pin, post(21, 5), *old), (7, 1))
            self.assertEqual(job.state()['schedule']['groupsRead']['Test0']['pinned'], ['20'])
            self.assertEqual(visit(pin, post(22, 1), post(21, 5), *old), (3, 1))
