import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from aquaintel import door
from aquaintel.__main__ import Store


class DoorTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home/'data'
        patcher = patch('aquaintel.ui.BASE', self.root/'ui')
        patcher.start()
        self.addCleanup(patcher.stop)
        self.save('1')

    def save(self, pid):
        store = Store(self.root/'ui'/'run'/'demo'/'comments')
        store.add(dict(id=pid, url=f'https://www.facebook.com/groups/demo/posts/{pid}/', text='Cần mua cá congo '+pid,
                       collected_at='2026-12-01T05:00:00+00:00', comments=[]))
        store.export()
        store.db.close()

    def open(self):
        made = door.server(self.root, port=0)
        threading.Thread(target=made.serve_forever, daemon=True).start()
        self.addCleanup(made.server_close)
        self.addCleanup(made.shutdown)
        return made

    def ask(self, made, path, token=None, **body):
        web = HTTPConnection('127.0.0.1', made.server_port, timeout=10)
        self.addCleanup(web.close)
        web.request('POST', path, json.dumps(body), {'Authorization': 'Bearer '+(token or made.token)})
        answer = web.getresponse()
        return answer.status, json.loads(answer.read())

    def test_listens_on_this_machine_only_and_needs_the_key(self):
        made = self.open()
        self.assertEqual(made.server_address[0], '127.0.0.1')
        self.assertEqual((self.root/'door.json').stat().st_mode & 0o777, 0o600)
        for path in ('/hello', '/posts', '/cash', '/delete'):
            self.assertEqual(self.ask(made, path, token='x')[0], 401)
        self.assertTrue(door.answers(made.token, made.server_port))
        self.assertFalse(door.answers('x', made.server_port))
        for path in ('/start', '/schedule', '/fanpage'):
            self.assertEqual(self.ask(made, path)[0], 404)

    def test_weekly_search_starts_through_the_door(self):
        from aquaintel import supply, ui
        began = threading.Event()

        def find(*a, **k):
            began.set()
            return [], [], []
        desk = supply.Desk(self.root, self.home, find, lambda *a, **k: [])
        with patch.dict(ui.SUPPLY, {self.root: desk}), patch.object(supply.Desk, 'due', side_effect=[True]+[False]*99), \
                patch('aquaintel.ui.announced', return_value=None):
            self.open().weekly()
            self.assertTrue(began.wait(10))
            desk.thread.join(5)
            self.assertIn('Tìm xong', desk.handle({})['run']['message'])

    def test_a_post_saved_by_another_process_shows_at_the_next_request(self):
        made = self.open()
        self.assertEqual(self.ask(made, '/posts')[1]['total'], 1)
        self.save('2')
        self.assertEqual(self.ask(made, '/posts')[1]['total'], 2)

    def test_does_not_delete_under_a_running_scan_of_the_app(self):
        made = self.open()
        (self.root/'ui'/'embedded.json').write_text(json.dumps(dict(active=True, key='ui/run/demo/comments')))
        self.assertEqual(self.ask(made, '/delete', ids=['1'])[0], 400)
        (self.root/'ui'/'embedded.json').write_text(json.dumps(dict(active=False)))
        self.assertEqual(self.ask(made, '/delete', ids=['1'])[0], 200)

    def test_a_new_key_replaces_the_old_one(self):
        old = door.key(self.root)
        self.assertEqual(door.key(self.root), old)
        self.assertNotEqual(door.key(self.root, new=True), old)

    def test_refuses_another_data_folder_than_the_sync_hub(self):
        pointer = self.home/'Library/Application Support/AquaIntelHub/database-path'
        door.check_store(self.root, self.home)
        pointer.parent.mkdir(parents=True)
        pointer.write_text(str(self.root))
        door.check_store(self.root, self.home)
        pointer.write_text('/elsewhere/data')
        with self.assertRaises(SystemExit):
            door.check_store(self.root, self.home)

    def test_leaves_another_service_on_the_public_port_alone(self):
        site = lambda proxy: dict(Web={'mini.x.ts.net:443': dict(Handlers={'/': dict(Proxy=proxy)})})
        self.assertEqual(door.others({}), [])
        self.assertEqual(door.others(site(door.TARGET)), [])
        self.assertEqual(door.others(site('http://127.0.0.1:3000')), ['http://127.0.0.1:3000'])

    def test_settings_for_the_iphone_are_private(self):
        file = door.settings('mini.x.ts.net', 'abc-_', self.home)
        self.assertIn('AQUA_HOST = mini.x.ts.net\nAQUA_KEY = abc-_\n', file.read_text())
        self.assertEqual(file.stat().st_mode & 0o777, 0o600)


if __name__ == '__main__':
    unittest.main()
