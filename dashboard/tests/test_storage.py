import json
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from aquaintel import sync, ui
from aquaintel.__main__ import Store
from aquaintel.listener import listener, offer
from aquaintel.native import EmbeddedJob
from aquaintel.storage import storage


class Idle:
    proc = output = None

    def __init__(self):
        self.lock = threading.RLock()


class StorageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()/'data'
        for name, value in (('BASE', self.root/'ui'),):
            patcher = patch('aquaintel.ui.'+name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.job = Idle()

    def save(self, run, rows):
        folder = self.root/'ui'/run/'demo'/'comments'
        store = Store(folder)
        for pid, day in rows:
            store.add(dict(id=pid, url='https://www.facebook.com/groups/demo/posts/'+pid+'/', text='Cần mua cá congo '+pid,
                           collected_at=day+'T05:00:00+00:00', comments=[dict(id='c'+pid, text='ib')]))
        store.export()
        store.db.close()
        return f'ui/{run}/demo/comments'

    def ask(self, action, **body):
        return storage(self.root, self.job, dict(body, action=action), lambda: ui.classify_rows(ui.aggregate_rows()))

    def test_favorites_survive_a_restart_and_reject_bad_input(self):
        self.root.mkdir(parents=True, exist_ok=True)
        self.assertEqual(ui.favorites(), [])
        ui.set_favorite('1', True)
        ui.set_favorite('2', True)
        ui.set_favorite('1', True)
        self.assertEqual(ui.favorites(), ['2', '1'])
        ui.set_favorite('2', False)
        ui.set_favorite('9', False)
        self.assertEqual(ui.favorites(), ['1'])
        for pid, on in ((1, True), ('', True), ('1', 1), ('x'*201, True)):
            with self.assertRaises(ValueError):
                ui.set_favorite(pid, on)
        self.assertEqual(ui.favorites(), ['1'])

    def drop(self, *parts, **more):
        rows = self.ask('check', parts=list(parts), **more)['rows']
        return self.ask('delete', parts=list(parts), rows=rows, **more)

    def test_days_count_a_post_once_as_new(self):
        self.save('a', [('1', '2026-12-20'), ('2', '2026-12-20')])
        self.save('b', [('2', '2026-12-21'), ('3', '2026-12-21')])
        state = self.ask('list')
        self.assertEqual([(d['day'], d['posts'], d['new'], d['comments']) for d in state['days']],
                         [('2026-12-21', 2, 1, 1), ('2026-12-20', 2, 2, 2)])
        self.assertEqual((state['posts'], state['days'][0]['buying']), (3, 1))

    def test_delete_whole_run_keeps_posts_seen_elsewhere(self):
        a = self.save('a', [('1', '2026-12-20'), ('2', '2026-12-20')])
        self.save('b', [('2', '2026-12-21')])
        self.ask('list')
        self.assertEqual(self.ask('check', parts=[[a, '2026-12-20']])['gone'], 1)
        state = self.drop([a, '2026-12-20'])
        self.assertFalse((self.root/'ui'/'a').exists())
        self.assertTrue((self.root/'ui').exists())
        self.assertEqual([r['id'] for r in ui.aggregate_rows()], ['2'])
        self.assertEqual(state['posts'], 1)
        with sqlite3.connect(self.root/'classification.sqlite') as db:
            self.assertEqual(db.execute('SELECT DISTINCT post_id FROM labels').fetchall(), [('2',)])

    def test_one_day_of_a_growing_archive(self):
        key = self.save('hunt', [('1', '2026-12-20'), ('2', '2026-12-21')])
        state = self.drop([key, '2026-12-20'])
        self.assertEqual([(p['day'], p['kind'], p['posts']) for p in state['parts']], [('2026-12-21', 'hunt', 1)])
        store = Store(self.root/key)
        self.assertEqual(store.ids, {'2'})
        store.db.close()

    def test_changed_running_and_unknown_parts_are_refused(self):
        key = self.save('a', [('1', '2026-12-20')])
        for body in (dict(parts=[[key, '2026-12-20']], rows=5), dict(parts=[['../x', '2026-12-20']], rows=1),
                     dict(parts=[], rows=0), dict(extras=['cash'], rows=0), dict(parts=[[key, '2026-12-19']], rows=1)):
            with self.assertRaises(ValueError):
                self.ask('delete', **body)
        (self.root/'ui'/'embedded.json').write_text(json.dumps(dict(key=key, active=True)))
        with self.assertRaisesRegex(ValueError, 'đang quét'):
            self.ask('delete', parts=[[key, '2026-12-20']], rows=1)
        self.assertTrue(self.ask('list')['parts'][0]['busy'])
        self.assertEqual(len(ui.aggregate_rows()), 1)

    def test_last_run_can_go_while_the_schedule_rests(self):
        key = self.save('a', [('1', '2026-12-20')])
        plan = dict(enabled=True, groups=['demo'], minutes=60, results=[], next_at=time.time()+3600)
        (self.root/'ui'/'embedded.json').write_text(json.dumps(dict(key=key, active=False, token='t', schedule=plan, options=dict(hunt=False))))
        self.job = EmbeddedJob(self.root/'ui')
        self.drop([key, '2026-12-20'])
        self.assertEqual((self.job.state()['rows'], self.job.state()['key'], self.job.poll()), ([], None, {}))

    def test_cleared_alerts_do_not_ring_again(self):
        self.save('a', [('1', '2026-12-20')])
        path = self.root/'listener.sqlite'
        listener(path, dict(action='save', kind='buy', words='congo'), ui.aggregate_rows)
        self.assertEqual(self.ask('list')['extras'][0]['count'], 1)
        self.drop(extras=['alerts'])
        offer(path, ui.aggregate_rows())
        state = listener(path, {}, ui.aggregate_rows)
        self.assertEqual((state['alerts'], state['unread'], len(state['rules'])), ([], 0, 1))
        self.assertEqual(len(ui.aggregate_rows()), 1)

    def test_paired_mac_leaves_an_empty_archive(self):
        key = self.save('a', [('1', '2026-12-20')])
        with sync.closing(sync.connection(self.root)) as db, db:
            sync.put(db, role='client', paired_role='client')
        with sync.transaction(self.root) as db:
            before = sync.snapshot(db, self.root)
        self.assertEqual(self.drop([key, '2026-12-20'])['parts'], [])
        with sync.transaction(self.root) as db:
            after = sync.snapshot(db, self.root)
        name = next(k for k in before if k.startswith('mirror/'))
        self.assertEqual(after[name][1], [])
        self.assertGreater(after[name][0], before[name][0])


if __name__ == '__main__':
    unittest.main()
