from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json
import stat
import threading

from aquaintel import fanpage as module
from aquaintel.fanpage import Fanpage, GraphError, Unconfirmed, compose, now
from aquaintel.ui import HOST, Handler, ThreadingHTTPServer

TOKEN = 'T' * 40
SHOP = dict(ship='Ship toàn quốc ạ.', address='Quận 7')
GOODS = [dict(name='Cá Congo', aliases='Congo', size='5 cm', price=60000, unit='con', stock=1, note=''),
         dict(name='Hồng mi', aliases='Fila', size='', price=0, unit='con', stock=1, note=''),
         dict(name='Neon', aliases='', size='', price=5000, unit='con', stock=0, note='')]


class Fake:
    """In-memory Facebook. Never opens a socket."""
    def __init__(self):
        self.pages = [dict(id='P1', name='Page tập', access_token='page-token-1')]
        self.threads, self.posts, self.sent = {}, [], []
        self.fail = {}
        self.count = 0

    def say(self, person, text, who=None, ago=0):
        self.count += 1
        when = now() - timedelta(minutes=ago) + timedelta(milliseconds=self.count)
        self.threads.setdefault(person, []).insert(0, dict(
            id=f'm{self.count}', message=text, created_time=when.isoformat(),
            **{'from': dict(id=who or person, name=who or 'Khách '+person)}))

    def comment(self, text, person='C1', ident='c1', post='Bán cá Congo'):
        self.posts = [dict(id='post', message=post, comments=dict(data=[dict(
            id=ident, message=text, created_time=now().isoformat(), **{'from': dict(id=person, name='Khách')})]))]

    def __call__(self, path, token='', params=None, body=None):
        for part, error in self.fail.items():
            if path.endswith(part):
                raise error
        if path == 'oauth/access_token':
            return dict(access_token='L'*40)
        if path == 'me/accounts':
            return dict(data=self.pages)
        if path.endswith('/conversations'):
            return dict(data=[dict(id='t'+k, link='/x', messages=dict(data=v)) for k, v in self.threads.items()])
        if path.endswith('/feed'):
            return dict(data=self.posts)
        if body is not None:
            self.sent.append((path, body))
            if path.endswith('/messages') and 'id' in body['recipient']:
                self.say(body['recipient']['id'], body['message']['text'], 'P1')
                return dict(message_id=f'm{self.count}')
            return dict(message_id='private', id='reply')
        raise AssertionError(path)


class TestCompose(TestCase):
    def ask(self, text, **extra):
        return compose(text, GOODS, SHOP, **extra)

    def test_answers_from_catalog(self):
        reply, reason = self.ask('Congo giá bao nhiêu shop')
        self.assertIn('60.000đ/con', reply)
        self.assertEqual(reason, '')
        reply, reason = self.ask('còn hàng không ạ', context=['cho hỏi con congo'])
        self.assertIn('Congo', reply)
        self.assertEqual(reason, '')
        self.assertIn('tạm hết hàng', self.ask('neon còn không')[0])
        self.assertEqual(self.ask('phí ship bao nhiêu'), (SHOP['ship'], ''))
        self.assertIn('Quận 7', self.ask('shop ở đâu vậy')[0])
        self.assertEqual(self.ask('alo shop ơi')[1], '')
        self.assertIsNone(self.ask('dạ cảm ơn shop')[0])

    def test_never_invents(self):
        self.assertEqual(self.ask('fila giá sao')[1], 'Có hàng chưa nhập giá')
        self.assertTrue(self.ask('giá cá rồng bạch kim bao nhiêu')[1])
        self.assertTrue(self.ask('giá sao', asked=True)[1])
        self.assertTrue(compose('có ship không', GOODS, dict(ship='', address=''))[1])
        self.assertTrue(compose('shop ở đâu', GOODS, dict(ship='', address=''))[1])

    def test_hands_off(self):
        for text in ['cho em 10 con congo', 'congo bớt không shop', 'congo hôm qua mua bị chết rồi', 'gặp chủ shop',
                     'congo nuôi chung hồng mi được không', '0901 234 567', 'chốt congo', 'giá sỉ congo', '',
                     'hôm nay trời đẹp quá đi thôi']:
            self.assertTrue(self.ask(text)[1], text)


class TestFanpage(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/'fanpage.sqlite'
        self.fb = Fake()
        self.app = Fanpage(self.path, self.fb)
        self.app.handle(dict(action='connect', token=TOKEN))
        self.app.handle(dict(action='product', name='Cá Congo', aliases='Congo', price=60000, stock=True))

    def items(self):
        return {i['id']: i for i in self.app.handle(dict(action='check'))['items']}

    def auto(self, only_testers=False):
        self.app.handle(dict(action='mode', mode='auto', only_testers=only_testers))

    def test_draft_mode_sends_only_on_click(self):
        self.fb.say('A', 'giá congo bao nhiêu')
        item, = self.items().values()
        self.assertEqual((item['state'], self.fb.sent), ('draft', []))
        self.assertIn('trợ lý tự động', item['draft'])
        # Turning auto on later must not release old drafts.
        self.auto()
        self.items()
        self.assertEqual(self.fb.sent, [])
        self.app.handle(dict(action='send', page='P1', id=item['id'], text='Dạ 60k ạ'))
        self.assertEqual(self.fb.sent[0][1]['recipient'], {'id': 'A'})
        with self.assertRaises(ValueError):
            self.app.handle(dict(action='send', page='P1', id=item['id'], text='Lần hai'))
        self.assertEqual(len(self.fb.sent), 1)

    def test_auto_replies_once_and_stays_running(self):
        self.auto()
        self.fb.say('A', 'giá congo')
        self.items()
        self.items()
        self.assertEqual(len(self.fb.sent), 1)
        self.fb.say('A', 'còn hàng không')
        items = self.items()
        self.assertEqual(len(self.fb.sent), 2)
        self.assertNotIn('trợ lý', self.fb.sent[1][1]['message']['text'])
        self.assertFalse(any(i['paused'] for i in items.values()))
        self.fb.say('A', 'cho em 10 con')
        self.assertIn('handoff', [i['state'] for i in self.items().values()])
        self.assertEqual(len(self.fb.sent), 2)

    def test_only_testers_guard(self):
        self.auto(only_testers=True)
        self.fb.say('A', 'giá congo')
        self.items()
        self.assertEqual(self.fb.sent, [])
        self.app.handle(dict(action='person', page='P1', person='A', tester=True, paused=False))
        self.fb.say('A', 'congo còn không')
        self.items()
        self.assertEqual(len(self.fb.sent), 1)

    def test_manual_reply_pauses_until_resumed(self):
        self.auto()
        self.fb.say('A', 'chốt nha')
        self.items()
        self.fb.say('A', 'Ok em gửi', 'P1')
        item, = self.items().values()
        self.assertEqual((item['state'], item['paused']), ('answered', 1))
        self.fb.say('A', 'giá congo')
        self.items()
        self.assertEqual(self.fb.sent, [])
        self.app.handle(dict(action='person', page='P1', person='A', tester=False, paused=False))
        self.fb.say('A', 'congo giá sao')
        self.items()
        self.assertEqual(len(self.fb.sent), 1)

    def test_old_messages_and_images(self):
        self.auto()
        self.fb.say('OLD', 'giá congo', ago=60)
        self.fb.say('IMG', '')
        items = list(self.items().values())
        self.assertEqual([(i['person'], i['state']) for i in items], [('IMG', 'handoff')])

    def test_comment_private_then_public(self):
        self.auto()
        self.fb.comment('xin giá')
        self.items()
        self.items()
        self.assertEqual([p for p, _ in self.fb.sent], ['P1/messages', 'c1/comments'])
        self.assertEqual(self.fb.sent[0][1]['recipient'], {'comment_id': 'c1'})
        self.assertIn('60.000đ', self.fb.sent[0][1]['message']['text'])
        self.fb.comment('đẹp quá', ident='c2')
        self.assertEqual(self.items()['c2']['state'], 'skipped')
        self.fb.comment('giá congo', ident='c3')
        self.assertEqual(self.items()['c3']['state'], 'draft')

    def test_unknown_and_failed_sends(self):
        self.auto()
        self.fb.fail = {'/messages': Unconfirmed('Mất kết nối')}
        self.fb.say('A', 'giá congo')
        self.items()
        self.fb.fail = {}
        item, = self.items().values()
        self.assertEqual((item['state'], self.fb.sent), ('unknown', []))
        self.fb.fail = {'/messages': GraphError('từ chối', 10)}
        self.fb.say('B', 'giá congo')
        failed = next(i for i in self.items().values() if i['person'] == 'B')
        self.assertEqual(failed['state'], 'failed')
        self.fb.fail = {}
        self.app.handle(dict(action='send', page='P1', id=failed['id'], text='Dạ 60k'))
        self.assertEqual(len(self.fb.sent), 1)

    def test_crash_mid_send_is_not_retried(self):
        self.fb.say('A', 'giá congo')
        item, = self.items().values()
        with self.app.db() as db:
            db.execute("UPDATE items SET state='sending'")
        state = Fanpage(self.path, self.fb).handle(dict(action='check'))
        self.assertEqual(state['items'][0]['state'], 'unknown')
        self.assertEqual(self.fb.sent, [])

    def test_expired_token_stops_and_one_channel_failure_does_not(self):
        self.fb.fail = {'/feed': GraphError('thiếu quyền', 200)}
        self.fb.say('A', 'giá congo')
        state = self.app.handle(dict(action='check'))
        self.assertIn('Bình luận', state['error'])
        self.assertEqual(len(state['items']), 1)
        self.fb.fail = {'/conversations': GraphError('hết hạn', 190)}
        self.assertEqual(self.app.handle(dict(action='check'))['mode'], 'off')

    def test_hourly_cap(self):
        self.auto()
        for person in 'ABC':
            self.fb.say(person, 'giá congo')
        with patch.object(module, 'HOURLY_CAP', 2):
            self.items()
        self.assertEqual(len(self.fb.sent), 2)

    def test_swap_page_resets_and_hides_old_queue(self):
        self.auto()
        self.fb.say('A', 'cho em 10 con')
        self.assertEqual(len(self.items()), 1)
        old = next(iter(self.items()))
        self.fb.threads = {}
        self.fb.pages = [dict(id='P1', name='Tập', access_token='a'), dict(id='P2', name='Aqua', access_token='b')]
        state = self.app.handle(dict(action='connect', token=TOKEN))
        self.assertEqual([c['id'] for c in state['choices']], ['P1', 'P2'])
        self.assertEqual(state['page'], 'P1')
        state = self.app.handle(dict(action='connect', token=TOKEN, page_id='P2'))
        self.assertEqual((state['name'], state['mode'], state['only_testers'], state['items']), ('Aqua', 'draft', True, []))
        self.assertEqual(len(state['products']), 1)
        with self.assertRaises(ValueError):
            self.app.handle(dict(action='send', page='P1', id=old, text='nhầm Page'))

    def test_http_never_returns_token(self):
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        with patch('aquaintel.ui.BASE', self.path.parent/'ui'), ThreadingHTTPServer((HOST, 0), Handler) as server:
            server.secret, server.job, server.fanpage = 'fixture', None, self.app
            threading.Thread(target=server.serve_forever, daemon=True).start()
            base = f'http://{HOST}:{server.server_port}'
            def send(origin):
                return urlopen(Request(base+'/fanpage', b'{"action":"list"}', {'Origin': origin, 'Content-Type': 'application/json'}))
            try:
                with send(base) as response:
                    raw = response.read().decode()
                self.assertTrue(json.loads(raw)['connected'])
                self.assertNotIn('page-token-1', raw)
                with self.assertRaises(HTTPError) as caught:
                    send('https://evil.example')
                caught.exception.close()
                for asset in ('/fanpage.js', '/fanpage.css'):
                    with urlopen(base+asset) as response:
                        self.assertEqual(response.status, 200)
            finally:
                server.shutdown()
