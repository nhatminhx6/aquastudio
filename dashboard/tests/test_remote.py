import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from aquaintel import door, remote, sync, ui
from aquaintel.__main__ import Store
from aquaintel.native import EmbeddedJob


class RemoteTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home/'mini'/'data'
        patcher = patch('aquaintel.ui.BASE', self.root/'ui')
        patcher.start()
        self.addCleanup(patcher.stop)
        self.save(self.root, '1')
        self.door = self.serve(door.server(self.root, port=0))
        self.calls = []
        self.mini = remote.Mini('mini', self.door.token, self.connect)
        self.mac = self.serve(remote.server(self.mini, 'native'))

    def connect(self):
        self.calls.append(1)
        return HTTPConnection('127.0.0.1', self.door.server_port, timeout=10)

    def serve(self, made):
        threading.Thread(target=made.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(made.server_close)
        self.addCleanup(made.shutdown)
        return made

    def save(self, root, pid):
        store = Store(root/'ui'/'run'/'demo'/'comments')
        store.add(dict(id=pid, url=f'https://www.facebook.com/groups/demo/posts/{pid}/', text='Cần mua cá congo '+pid,
                       collected_at='2026-12-01T05:00:00+00:00', comments=[]))
        store.export()
        store.db.close()

    def ask(self, path, body=None, port=None, **headers):
        port = port or self.mac.server_port
        web = HTTPConnection('127.0.0.1', port, timeout=20)
        self.addCleanup(web.close)
        if body is None:
            web.request('GET', path, headers=headers)
        else:
            web.request('POST', path, json.dumps(body), {'Origin': f'http://127.0.0.1:{port}', 'Content-Type': 'application/json'} | headers)
        answer = web.getresponse()
        data = answer.read()
        return answer.status, json.loads(data) if 'json' in (answer.getheader('Content-Type') or '') else data

    def app(self):
        """The AquaIntel app, open on the Mac mini."""
        made = ThreadingHTTPServer(('127.0.0.1', 0), ui.Handler)
        made.secret, made.job = 'its-own', EmbeddedJob(self.root/'ui')
        self.serve(made)
        lock = ui.announce(made.server_port)
        self.addCleanup(lock.close)
        return made, lock

    def test_the_whole_page_comes_from_the_mac_mini(self):
        self.assertIn(b'AquaIntel', self.ask('/')[1])
        self.assertEqual(self.ask('/ledger.js')[0], 200)
        self.assertEqual([r['id'] for r in self.ask('/archive/rows/*')[1]], ['1'])

    def test_what_is_written_here_is_on_the_mac_mini_for_every_device(self):
        entry = dict(action='create', day='2026-12-01', kind='out', category='Cá', name='Congo', qty=2, unit='con', price=50, note='')
        status, answer = self.ask('/ledger', entry)
        self.assertEqual(status, 200, answer)
        self.assertTrue((self.root/'cashbook.sqlite').is_file())
        self.assertEqual(self.ask('/favorite', dict(id='1', on=True))[0], 200)
        phone = json.loads(self.mini.ask('POST', '/posts', b'{"favorite":true}')[2])
        self.assertEqual(phone['total'], 1)

    def test_an_answer_is_sent_again_only_after_it_changed(self):
        first = self.ask('/archive/rows/*')
        tag = self.mini.kept['/mac/archive/rows/*'][0]
        seen = []
        original = self.mini.exchange
        self.mini.exchange = lambda *a: seen.append(original(*a)) or seen[-1]
        self.assertEqual(self.ask('/archive/rows/*'), first)
        self.assertEqual((seen[0][0], seen[0][2]), (304, b''))
        self.save(self.root, '2')
        self.assertEqual(len(self.ask('/archive/rows/*')[1]), 2)
        self.assertNotEqual(self.mini.kept['/mac/archive/rows/*'][0], tag)

    def test_this_mac_never_scans(self):
        made, _ = self.app()
        made.job.schedule(dict(urls=['https://www.facebook.com/groups/demo/'], minutes=60, limit=5, comments=False))
        self.assertTrue(made.job.poll())
        self.assertEqual(self.ask('/native', **{'X-Aqua': 'native'}), (200, {}))
        self.assertEqual(self.ask('/native', dict(token='x'), **{'X-Aqua': 'native'}), (200, {}))

    def test_steers_the_scan_of_the_open_app(self):
        self.assertFalse(self.ask('/state')[1]['embedded'])
        plan = dict(urls=['https://www.facebook.com/groups/demo/'], minutes=60, limit=5, comments=False)
        self.assertEqual(self.ask('/schedule', plan)[0], 400)
        made, lock = self.app()
        self.assertTrue(self.ask('/state')[1]['embedded'])
        self.assertEqual(self.ask('/schedule', plan)[0], 200)
        self.assertTrue(made.job.scheduled)
        self.assertEqual(self.ask('/stop', {})[0], 200)
        self.assertFalse(made.job.scheduled)
        lock.close()
        self.assertIsNone(ui.announced())
        self.assertFalse(self.ask('/state')[1]['embedded'])

    def test_a_second_app_does_not_take_over(self):
        made, _ = self.app()
        self.assertIsNone(ui.announce(1))
        self.assertEqual(ui.announced(), made.server_port)

    def test_needs_the_key_and_keeps_it_from_the_page(self):
        port = self.door.server_port
        for path in ('/mac/', '/mac/state'):
            self.assertEqual(self.ask(path, port=port)[0], 401)
        for path in ('/mac/ledger', '/sync'):
            self.assertEqual(self.ask(path, {}, port=port)[0], 401)
        self.assertNotIn(self.door.token.encode(), self.ask('/')[1])
        for path in door.PRIVATE:
            self.assertEqual(self.mini.ask('POST', '/mac'+path, b'{"action":"status"}')[0], 404)
        for path in ('/start', '/schedule', '/fanpage'):
            self.assertEqual(self.mini.ask('POST', path, b'{}')[0], 404)

    def test_other_sites_cannot_use_this_mac(self):
        self.assertEqual(self.ask('/ledger', dict(action='list'), Origin='https://evil.example')[0], 403)
        self.assertEqual(self.ask('/state', Host='evil.example')[0], 403)

    def test_says_so_when_the_mac_mini_is_away(self):
        def away():
            self.calls.append(1)
            raise OSError
        self.mini.connect = away
        status, page = self.ask('/')
        self.assertEqual(status, 502)
        self.assertIn('Chưa nối được Mac mini', page.decode())
        self.calls.clear()
        status, answer = self.ask('/ledger', dict(action='list'))
        self.assertEqual((status, len(self.calls)), (502, 1))  # A write is never sent twice.
        self.assertIn('Chưa chắc', answer['error'])

    def test_shows_its_role_instead_of_the_settings_of_the_mac_mini(self):
        self.assertEqual(self.ask('/db-sync', dict(action='status'))[1]['role'], 'mini')
        self.assertEqual(self.ask('/phone', dict(action='status'))[0], 404)

    def test_hands_over_what_only_this_mac_has(self):
        here = self.home/'mac'/'data'
        sync.configure(self.root, dict(role='hub'))
        self.assertIsNone(remote.hand_over(here, self.mini))
        self.save(here, '7')
        with self.assertRaises(ValueError):
            remote.hand_over(here, self.mini)
        sync.configure(here, dict(role='client', host='a@b.local', path='/x', minutes=0))
        sent, _ = remote.hand_over(here, self.mini)
        self.assertGreater(sent, 0)
        self.assertEqual({r['id'] for r in self.ask('/archive/rows/*')[1]}, {'1', '7'})
        self.assertTrue((here/'ui'/'run'/'demo'/'comments'/'posts.json').is_file())

    def test_a_conflict_or_a_refusal_stops_the_change(self):
        here = self.home/'mac'/'data'
        self.save(here, '7')
        sync.configure(here, dict(role='client', host='a@b.local', path='/x', minutes=0))
        with self.assertRaises(ValueError):  # The other side is not the hub.
            remote.hand_over(here, self.mini)
        self.mini.key = 'wrong'
        with self.assertRaisesRegex(ValueError, 'khóa'):
            self.mini.call('/hello', {})

    def test_reads_the_settings_of_the_mac_mini(self):
        file = door.settings('mini.x.ts.net', 'k'*43, self.home)
        self.assertEqual(remote.read_settings(file), dict(host='mini.x.ts.net', key='k'*43))
        file.write_text('AQUA_HOST =\nAQUA_KEY =\n')
        with self.assertRaises(SystemExit):
            remote.read_settings(file)
        remote.write(dict(host='h', key='k'), self.home/'x'/'mini.json')
        self.assertEqual((self.home/'x'/'mini.json').stat().st_mode & 0o777, 0o600)


class FinderTest(unittest.TestCase):
    def test_asks_dns_directly_when_macos_cannot(self):
        finder = remote.Finder()
        finder.PATIENCE = .05
        hang = threading.Event()
        self.addCleanup(hang.set)
        with patch('aquaintel.remote.socket.getaddrinfo', side_effect=lambda *a: hang.wait(5) and []), \
             patch('aquaintel.remote.subprocess.run') as dig:
            dig.return_value.stdout = 'alias.example.\n192.0.2.7\n'
            self.assertEqual(finder.addresses('mini'), ['192.0.2.7'])
            self.assertEqual(finder.addresses('mini'), ['192.0.2.7'])
            self.assertEqual(dig.call_count, 1)

    def test_uses_macos_when_it_answers(self):
        finder = remote.Finder()
        with patch('aquaintel.remote.socket.getaddrinfo', return_value=[(2, 1, 6, '', ('192.0.2.8', 443))]), \
             patch('aquaintel.remote.subprocess.run') as dig:
            self.assertEqual(finder.addresses('mini'), ['192.0.2.8'])
            dig.assert_not_called()

    def test_forgets_an_address_that_no_longer_answers(self):
        finder = remote.Finder()
        with patch.object(finder, 'system', return_value=['192.0.2.9']), \
             patch('aquaintel.remote.socket.create_connection', side_effect=ConnectionRefusedError):
            with self.assertRaises(OSError):
                finder.dial('mini', 443, 5)
        self.assertEqual(finder.known, {})

    def test_no_address_is_an_error(self):
        finder = remote.Finder()
        with patch.object(finder, 'system', return_value=[]), patch.object(finder, 'direct', return_value=[]):
            with self.assertRaises(OSError):
                finder.dial('mini', 443, 5)

if __name__ == '__main__':
    unittest.main()
