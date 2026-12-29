import json
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from aquaintel import suppliers
from aquaintel.supply import Desk, latest, watch

SITE = dict(name='Trại A', wholesale=True, proof='giá sỉ', phones=['0983110567'], fish=['Congo tetra', 'Tetra khác'], facebook='')


class SupplyTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        env = patch.dict('os.environ')
        env.start()
        self.addCleanup(env.stop)
        for name in suppliers.KEYS.values():
            suppliers.os.environ.pop(name, None)
        self.desk = self.make()

    def make(self, find=None, study=None):
        return Desk(self.root/'data', self.root, find or (lambda *a, **k: ([], [], [])), study or (lambda *a, **k: []))

    def put(self, name, **more):
        with closing(self.desk.open()) as db:
            suppliers.put(db, 'sites', name, dict(SITE, url=f'https://{name}/', **more))

    def test_mark_survives_merging(self):
        self.put('a.vn')
        row = self.desk.handle({})['suppliers'][0]
        self.assertEqual((row['state'], row['wanted']), ('', ['Congo tetra']))
        self.assertIn('Congo tetra', row['message'])
        self.assertNotIn('pleco', row['message'])
        self.desk.handle(dict(action='mark', key=row['key'], state='asked', note=' 50k từ 100 con '))
        self.put('b.vn')
        rows = self.desk.handle({})['suppliers']
        self.assertEqual([(r['state'], r['note'], len(r['sites'])) for r in rows], [('asked', '50k từ 100 con', 2)])
        for bad in (dict(state='x', note=''), dict(state='', note='a'*501), dict(state='', note='', key='lạ')):
            with self.assertRaises(ValueError):
                self.desk.handle(dict(dict(action='mark', key=row['key']), **bad))

    def test_keys_never_come_back(self):
        answer = self.desk.handle(dict(action='key', name='maps', value=' '+'x'*30+'\n'))
        self.assertEqual(answer['keys'], dict(maps=True, web=False))
        self.assertNotIn('x'*30, json.dumps(answer))
        with self.assertRaises(ValueError):
            self.desk.handle(dict(action='key', name='khac', value='x'*30))

    def test_run_once_and_stop(self):
        entered, go = threading.Event(), threading.Event()

        def find(db, keys, say):
            say('1/2 a.vn')
            entered.set()
            go.wait(5)
            say('2/2 b.vn')
            self.fail('Không dừng')
        self.desk = self.make(find)
        self.assertTrue(self.desk.handle(dict(action='run'))['run']['running'])
        entered.wait(5)
        # A second process sees it too.
        other = self.make()
        self.assertIn('a.vn', other.handle({})['run']['message'])
        with self.assertRaises(ValueError):
            other.handle(dict(action='run'))
        other.handle(dict(action='stop'))
        go.set()
        self.desk.thread.join(5)
        run = other.handle({})['run']
        self.assertFalse(run['running'])
        self.assertIn('Đã dừng', run['message'])

    def test_result_and_errors(self):
        shop = dict(name='Vựa', phone='0911 222 333', address='Q12', link='https://x', new=True)
        self.desk = self.make(lambda *a, **k: ([], [shop], ['hết lượt']), lambda *a, **k: ['a.vn: lỗi'])
        self.desk.handle(dict(action='run'))
        self.desk.thread.join(5)
        answer = self.desk.handle({})
        self.assertEqual(answer['run']['problems'], ['hết lượt', 'a.vn: lỗi'])
        self.assertEqual(answer['maps'], [shop])
        self.assertNotIn('Vựa'.encode(), (self.root/'data/suppliers.sqlite').read_bytes())

        def broken(*a, **k):
            raise KeyError('hỏng')
        self.desk = self.make(broken)
        self.desk.handle(dict(action='run'))
        self.desk.thread.join(5)
        self.assertIn('Bị lỗi', self.desk.handle({})['run']['message'])
        self.assertFalse(suppliers.busy(self.desk.path))

    def test_interrupted(self):
        with closing(self.desk.open()) as db:
            self.desk.tell(db, started='2026-12-29', finished='', message='Đang tìm', problems=[], stop=False)
        run = self.desk.handle({})['run']
        self.assertFalse(run['running'])
        self.assertIn('bị ngắt', run['message'])

    def test_latest_moment(self):
        plan = dict(day=0, hour=6)     # 28/12/2026 is a Monday.
        for at, slot in (((2026, 12, 28, 5, 59), (2026, 12, 21, 6)), ((2026, 12, 28, 6), (2026, 12, 28, 6)), ((2027, 1, 3, 23), (2026, 12, 28, 6))):
            self.assertEqual(latest(plan, datetime(*at).astimezone()), datetime(*slot).astimezone())

    def test_weekly(self):
        monday = datetime(2026, 12, 28, 6).astimezone()
        week = timedelta(days=7)
        with closing(self.desk.open()) as db:
            def due(at):
                return self.desk.due(db, at)

            def ran(at, finished=True):
                self.desk.tell(db, started=at.isoformat(), finished=at.isoformat() if finished else '', message='', problems=[], stop=False)
            self.assertFalse(due(monday+timedelta(hours=1)))     # Installed just now, so not before next week.
            self.assertFalse(due(monday+week-timedelta(minutes=1)))
            self.assertTrue(due(monday+week+timedelta(days=2)))     # The Mac was off on Monday.
            ran(monday+week+timedelta(days=2))
            self.assertFalse(due(monday+week+timedelta(days=3)))
            self.assertTrue(due(monday+2*week))
            ran(monday+2*week, finished=False)     # Cut off by a restart: once more, not for ever.
            self.assertTrue(due(monday+2*week+timedelta(minutes=5)))
            self.assertFalse(due(monday+2*week+timedelta(minutes=9)))
            self.assertTrue(due(monday+3*week))
            self.desk.handle(dict(action='plan', day=None, hour=6))
            self.assertFalse(due(monday+9*week))

    def test_plan_is_checked(self):
        self.assertEqual(self.desk.handle({})['plan'], dict(day=0, hour=6, alive=False))
        self.assertEqual(self.desk.handle(dict(action='plan', day=6, hour=22))['plan'], dict(day=6, hour=22, alive=False))
        for day, hour in ((7, 1), (True, 1), ('1', 1), (1, 24), (1, None)):
            with self.assertRaises(ValueError):
                self.desk.handle(dict(action='plan', day=day, hour=hour))

    def test_watch_goes_on_after_a_failure(self):
        done, asked = threading.Event(), []

        def start():
            asked.append(self.desk.handle({})['plan']['alive'])
            if len(asked) == 2:
                done.set()
            raise OSError('mất mạng')
        with patch.object(self.desk, 'due', return_value=True), patch('builtins.print'):
            watch(self.desk, start, done, .01)
        self.assertEqual(asked, [True, True])
        self.assertFalse(self.desk.handle({})['plan']['alive'])


if __name__ == '__main__':
    unittest.main()
