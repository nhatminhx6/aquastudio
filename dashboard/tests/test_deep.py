import http.server
import json
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from aquaintel import deep, ui
from aquaintel.__main__ import Store


def item(name, category='equipment', **more):
    return dict(name=name, category=category, **more)


class Checking(TestCase):
    def one(self, text, **answer):
        return deep.checked(dict(kind='offer', items=[item(**answer)]), text)['items']

    def test_value_must_match_the_words_of_the_post(self):
        text = 'Minitawan 10 vĩ 150, đèn 1tr5, hồ 3.0.0, lọc 7xị5, gọi 0903366339'
        for written, value in (('10 vĩ 150', 150_000), ('1tr5', 1_500_000), ('3.0.0', 300_000), ('7xị5', 750_000)):
            self.assertEqual(self.one(text, name='đèn', price_text=written, price_vnd=value)[0]['price'], value, written)
        for written, value in (('150', 1_500_000), ('200k', 200_000), ('', 150_000), ('0903366339', 903_366_339)):
            self.assertIsNone(self.one(text, name='đèn', price_text=written, price_vnd=value)[0]['price'], written)

    def test_hidden_price_is_not_guessed(self):
        self.assertIsNone(self.one('Bán két 4xx', name='két', price_text='4xx', price_vnd=400_000)[0]['price'])

    def test_invented_or_copied_names_are_dropped(self):
        self.assertEqual(self.one('Bán đèn neo cũ', name='cá rồng huyết long'), [])
        text = 'Thanh lý dọn nhà ưu tiên khách ở gần'
        self.assertEqual(self.one(text, name=text), [])
        self.assertEqual(self.one('Bán đèn neo', name='đèn neo', condition='mới 99%', size='60x40')[0], dict(
            name='đèn neo', category='equipment', price=None, written='', unit='', size='', condition=''))

    def test_hand_labels_and_known_groups_stay(self):
        found = dict(items=[dict(category='fish')])
        for label in (dict(categories=['unknown'], method='manual'), dict(categories=['tanks'], method='local')):
            self.assertEqual(deep.fill_label(label, found), label)
        self.assertEqual(deep.fill_label(dict(categories=['unknown'], method='local'), found)['categories'], ['fish'])


class Running(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()/'data'
        patch = mock.patch.object(ui, 'BASE', self.root/'ui')
        patch.start()
        self.addCleanup(patch.stop)
        store = Store(self.root/'ui'/'run'/'demo'/'comments')
        for pid, text in (('1', 'Thanh lý zorbax 12 đang chạy, 90 lấy luôn nha'), ('2', 'Thanh lý ZORBAX 12, đang chạy. 90 lấy luôn nha!'),
                          ('3', 'Thanh lý quatrix 34 còn tốt lắm nha'), ('4', 'Thanh lý hồ cá 633 giá 200k')):
            store.add(dict(id=pid, text=text, url='https://www.facebook.com/groups/demo/posts/'+pid+'/', collected_at='2026-12-20T05:00:00+00:00'))
        store.export()
        store.db.close()
        self.asked = []

    def rows(self):
        return {r['id']: r for r in ui.classify_rows(ui.aggregate_rows())}

    def runner(self, ask=None, **more):
        def answer(text, stopped):
            self.asked.append(text)
            return dict(kind='offer', items=[item(text.split()[2], price_text='90', price_vnd=90_000)])
        options = dict(ready=lambda: None, release=lambda: None, on_battery=lambda: False) | more
        return deep.Runner(self.root, lambda: list(self.rows().values()), ask=ask or answer, **options)

    def finish(self, runner):
        runner.thread.join(10)
        self.assertFalse(runner.thread.is_alive())
        return runner.state(count=True)

    def test_reads_only_unclear_posts_once_and_fills_the_gaps(self):
        runner = self.runner()
        self.assertEqual(runner.state(count=True)['waiting'], 2)
        runner.start()
        state = self.finish(runner)
        self.assertEqual((state['done'], state['waiting'], state['error'], len(self.asked)), (2, 0, '', 2))
        rows = self.rows()
        for pid in ('1', '2'):
            self.assertEqual((rows[pid]['market_categories'], rows[pid]['prices']), (['equipment'], ['90k']))
        self.assertEqual((rows['3']['prices'], rows['4']['ai_items'], rows['4']['prices']), ([], [], ['200k']))
        runner.start()
        self.assertEqual((self.finish(runner)['done'], len(self.asked)), (0, 2))

    def test_stop_keeps_finished_answers_and_continues_later(self):
        runner = self.runner()
        plain = runner.ask
        def first_then_stop(text, stopped):
            if self.asked:
                runner.stop()
                return None
            return plain(text, stopped)
        runner.ask = first_then_stop
        runner.start()
        state = self.finish(runner)
        self.assertEqual((state['done'], state['waiting']), (1, 1))
        self.assertIn('chạy tiếp', state['message'])
        runner.ask = plain
        runner.start()
        self.assertEqual(self.finish(runner)['waiting'], 0)

    def test_failures_stop_the_run_without_marking_posts_as_read(self):
        def broken(text, stopped):
            raise ConnectionRefusedError('x')
        runner = self.runner(broken)
        with mock.patch.object(runner.quit, 'wait'):
            runner.queue = lambda *a, **k: [(str(i), dict(id=str(i), text='a')) for i in range(5)]
            runner.start()
            runner.thread.join(10)
        self.assertIn('Ollama', runner.state()['error'])
        self.assertEqual(runner.answers.all(), {})

    def test_refuses_battery_and_a_second_window(self):
        with self.assertRaisesRegex(ValueError, 'pin'):
            self.runner(on_battery=lambda: True).start()
        hold = threading.Event()
        first = self.runner(lambda text, stopped: hold.wait(10) and None)
        first.start()
        with self.assertRaisesRegex(ValueError, 'khác'):
            self.runner().start()
        first.stop()
        hold.set()
        self.finish(first)

    def test_starts_alone_only_when_away_and_stops_when_the_user_is_back(self):
        idle, stamp = [0], [1]
        runner = self.runner(idle=lambda: idle[0])
        step = lambda: runner.watch_once(lambda: stamp[0], now=lambda: 5000)
        step()
        idle[0] = 700
        step()
        self.assertIsNone(runner.thread)            # Not switched on yet.
        runner.handle(dict(action='auto', on=True))
        idle[0] = 100
        step()
        self.assertIsNone(runner.thread)
        idle[0], hold = 700, threading.Event()
        runner.ask = lambda text, stopped: hold.wait(10) and None
        step()
        idle[0] = 2
        step()
        self.assertTrue(runner.quit.is_set())
        hold.set()
        runner.thread.join(10)
        runner.ask = lambda text, stopped: dict(kind='talk', items=[])
        idle[0] = 700
        step()
        runner.thread.join(10)
        step()                                       # Nothing waits: it settles until new posts come.
        with mock.patch.object(runner, 'queue') as asked:
            step()
            asked.assert_not_called()
            asked.return_value = []
            stamp[0] = 2
            step()
            asked.assert_called_once()

    def test_a_switch_turned_on_during_a_slow_count_is_reported(self):
        runner = self.runner()
        runner.queue = lambda *a, **k: runner.set_wanted(True) or []
        self.assertTrue(runner.state(count=True)['auto'])

    def test_a_run_started_by_hand_is_not_stopped_by_the_mouse(self):
        hold = threading.Event()
        runner = self.runner(lambda text, stopped: hold.wait(10) and None, idle=lambda: 0)
        runner.start()
        runner.watch_once(lambda: 1)
        self.assertFalse(runner.quit.is_set())
        runner.stop()
        hold.set()
        self.finish(runner)

    def test_corrections_reach_the_ai_without_phone_numbers(self):
        row = dict(text='Bán quatrix lh 0903366339', classification=dict(method='manual', categories=['materials']))
        said = deep.corrections([row, dict(text='x', classification=dict(method='local', categories=['fish']))])
        self.assertIn('materials', said)
        self.assertNotIn('0903366339', said)
        self.assertEqual(said.count('\n'), 1)

    def test_deleting_a_post_deletes_its_answer(self):
        runner = self.runner()
        runner.start()
        self.finish(runner)
        job = mock.Mock(lock=threading.RLock(), output=None, proc=None, spec=['lock', 'output', 'proc'])
        ui.erase_posts(self.root, job, ['1', '2'])
        self.assertEqual(len(runner.answers.all()), 1)

    def test_route(self):
        server = ui.ThreadingHTTPServer(('127.0.0.1', 0), ui.Handler)
        server.secret, server.job = None, ui.Job()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        from urllib.request import Request, urlopen
        base = f'http://127.0.0.1:{server.server_port}'
        with mock.patch.object(ui, 'RUNNERS', {self.root: self.runner()}):
            with urlopen(Request(base+'/deep', b'{"action":"count"}', {'Content-Type': 'application/json', 'Origin': base})) as reply:
                self.assertEqual(json.load(reply)['waiting'], 2)
        self.assertEqual(urlopen(base+'/deep.js').status, 200)


class Talking(TestCase):
    def serve(self, lines):
        class Fake(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers['Content-Length']))
                self.send_response(200)
                self.end_headers()
                for line in lines:
                    self.wfile.write(json.dumps(line).encode()+b'\n')
            def log_message(self, *args):
                pass
        server = http.server.HTTPServer(('127.0.0.1', 0), Fake)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return mock.patch.object(deep, 'HOST', ('127.0.0.1', server.server_port))

    def test_streamed_answer_stop_and_error(self):
        parts = [dict(message=dict(content='{"kind":"offer",')), dict(message=dict(content='"items":[]}'), done=True)]
        with self.serve(parts):
            self.assertEqual(deep.ask('Bán hồ'), dict(kind='offer', items=[]))
            self.assertIsNone(deep.ask('Bán hồ', stopped=lambda: True))
        with self.serve([dict(error='hết bộ nhớ')]), self.assertRaisesRegex(OSError, 'bộ nhớ'):
            deep.ask('Bán hồ')


class ReadyTest(TestCase):
    def ready(self, replies, opens=True, waits=30):
        with mock.patch.object(deep, 'installed', side_effect=replies), mock.patch.object(deep, 'open_ollama', return_value=opens) as opened, \
                mock.patch.object(deep, 'OPENING', waits), mock.patch.object(deep.time, 'sleep'):
            try:
                deep.ready()
            finally:
                self.opened = opened.call_count

    def test_running_ollama_is_left_alone(self):
        self.ready([{deep.MODEL}])
        self.assertEqual(self.opened, 0)

    def test_closed_ollama_is_opened_once_and_waited_for(self):
        self.ready([ConnectionRefusedError(), ConnectionRefusedError(), {deep.MODEL}])
        self.assertEqual(self.opened, 1)

    def test_readable_errors(self):
        refused = ConnectionRefusedError()
        for replies, options, said in (([refused], dict(opens=False), 'Không mở được'), ([refused, refused], dict(waits=0), 'chưa kết nối được'),
                                       ([refused, set()], {}, 'chưa có mô hình')):
            with self.subTest(said), self.assertRaisesRegex(ValueError, said):
                self.ready(replies, **options)
