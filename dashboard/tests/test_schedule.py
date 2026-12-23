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
