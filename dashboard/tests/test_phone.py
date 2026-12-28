import hashlib
import json
import ssl
import tempfile
import threading
import unittest
from http.client import HTTPSConnection
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from aquaintel import ui
from aquaintel.__main__ import Store
from aquaintel.deep import Answers, text_key
from aquaintel.ledger import ledger
from aquaintel.phone import Phone, nearby


class Idle:
    proc = output = None

    def __init__(self):
        self.lock = threading.RLock()


class PhoneTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()/'data'
        patcher = patch('aquaintel.ui.BASE', self.root/'ui')
        patcher.start()
        self.addCleanup(patcher.stop)
        store = Store(self.root/'ui'/'run'/'demo'/'comments')
        for pid, text in (('1', 'Cần mua cá congo'), ('2', 'Bán lọc thùng giá 300k'), ('3', 'Cần mua đèn')):
            store.add(dict(id=pid, url=f'https://www.facebook.com/groups/demo/posts/{pid}/', text=text,
                           collected_at=f'2026-12-0{pid}T05:00:00+00:00', comments=[dict(id='c'+pid, text='ib '+pid)]))
        store.export()
        store.db.close()
        self.phone = Phone(self.root, Idle(), port=0)
        self.addCleanup(self.phone.close)

    def pair(self, action='on'):
        state = self.phone.handle(dict(action=action))
        self.assertEqual(state['error'], '')
        self.code = {k: v[0] for k, v in parse_qs(urlsplit(state['link']).query).items()}

    def ask(self, path, token=None, **body):
        context = ssl.create_default_context()
        context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
        web = HTTPSConnection('127.0.0.1', int(self.code['p']), context=context, timeout=10)
        self.addCleanup(web.close)
        web.request('POST', path, json.dumps(body), {'Authorization': 'Bearer '+(token or self.code['t'])})
        self.seen = hashlib.sha256(web.sock.getpeercert(True)).hexdigest()
        answer = web.getresponse()
        return answer.status, json.loads(answer.read())

    def test_is_closed_until_switched_on_and_stays_on_after_a_restart(self):
        self.assertIsNone(self.phone.server)
        self.assertEqual(self.phone.handle(dict(action='status')), dict(on=False, error=''))
        self.pair()
        self.phone.close()
        again = Phone(self.root, Idle(), port=0)
        self.addCleanup(again.close)
        self.assertIsNotNone(again.server)
        self.assertEqual(again.server.token, self.code['t'])
        again.handle(dict(action='off'))
        self.assertIsNone(Phone(self.root, Idle(), port=0).server)

    def test_secrets_are_private_and_the_code_names_the_certificate(self):
        self.pair()
        self.assertEqual(self.ask('/posts')[0], 200)
        self.assertEqual(self.seen, self.code['c'])
        for name in ('phone.json', 'phone.pem'):
            self.assertEqual((self.root/name).stat().st_mode & 0o777, 0o600)

    def test_wrong_and_replaced_codes_are_refused(self):
        self.pair()
        old = self.code['t']
        self.assertEqual(self.ask('/storage', token='x')[0], 401)
        self.pair('reset')
        self.assertEqual(self.ask('/storage', token=old)[0], 401)
        self.assertEqual(self.ask('/storage')[0], 200)

    def test_only_viewing_and_managing_is_reachable(self):
        self.pair()
        for path in ('/start', '/seek', '/schedule', '/phone', '/db-sync', '/ledger', '/fanpage', '/'):
            self.assertEqual(self.ask(path)[0], 404)
        self.assertEqual(self.ask('/posts', limit=1000)[0], 400)

    def test_lists_filters_and_stars_posts(self):
        self.pair()
        everything = self.ask('/posts')[1]
        self.assertEqual([r['id'] for r in everything['rows']], ['3', '2', '1'])
        self.assertEqual(everything['counts']['want'], 2)
        self.assertEqual(everything['categories'], dict(fish=1, equipment=2))
        lamps = self.ask('/posts', kind='want', category='equipment')[1]
        self.assertEqual([r['id'] for r in lamps['rows']], ['3'])
        self.assertEqual((lamps['categories'], lamps['counts']), (dict(fish=1, equipment=1), dict(want=1, offer=1)))
        self.assertEqual(self.ask('/posts', kind='want', limit=1, offset=1)[1]['rows'][0]['id'], '1')
        self.assertEqual(self.ask('/posts', query='CONGO, không có')[1]['total'], 1)
        self.assertEqual(self.ask('/posts', group='khac')[1]['total'], 0)
        self.assertEqual(self.ask('/favorite', id='2', on=True)[0], 200)
        self.assertEqual([r['id'] for r in self.ask('/posts', favorite=True)[1]['rows']], ['2'])

    def add(self, *posts):
        store = Store(self.root/'ui'/'more'/'demo'/'comments')
        for pid, more in posts:
            store.add(dict(dict(id=pid, url=f'https://www.facebook.com/groups/demo/posts/{pid}/', text='',
                                collected_at='2026-12-09T05:00:00+00:00', comments=[]), **more))
        store.export()
        store.db.close()

    def test_leaves_out_posts_with_nothing_to_show(self):
        self.add(('7', {}), ('8', dict(images=['a.jpg'])), ('9', dict(comments=[dict(id='c9', text='giá sao')])))
        self.pair()
        seen = self.ask('/posts')[1]
        self.assertEqual({r['id'] for r in seen['rows']}, {'1', '2', '3', '8', '9'})
        self.assertEqual((seen['total'], seen['blank'], sum(seen['counts'].values()), seen['groups'][0]['count']), (5, 1, 5, 5))
        self.assertEqual({r['id']: r['pictures'] for r in seen['rows']}['8'], True)
        self.ask('/favorite', id='7', on=True)
        self.assertEqual([r['id'] for r in self.ask('/posts', favorite=True)[1]['rows']], ['7'])

    def test_filters_by_area(self):
        (self.root/'group_names.json').write_text(json.dumps(dict(demo='Hội cá cảnh TPHCM')))
        self.add(('5', dict(text='Bán hồ kv Q12')), ('6', dict(text='Bán hồ Q2, Dĩ An')), ('7', dict(text='Cần mua hồ ở Huế')))
        self.pair()
        ids = lambda **body: {r['id'] for r in self.ask('/posts', **body)[1]['rows']}
        self.assertEqual([ids(area=a) for a in ('TP.HCM', 'TP.HCM/Quận 2', 'Bình Dương', 'Huế', '~TP.HCM', '-')],
                         [{'5', '6'}, {'6'}, {'6'}, {'7'}, {'1', '2', '3'}, {'1', '2', '3'}])
        menu = self.ask('/posts', area='Huế')[1]['areas']  # Counts ignore the area already picked.
        self.assertEqual([(m['name'], [(o['name'], o['count']) for o in m['options']]) for m in menu], [
            ('TP.HCM', [('Cả TP.HCM', 2), ('Quận 2', 1), ('Quận 12', 1)]), ('Bình Dương', [('Cả Bình Dương', 1), ('Dĩ An', 1)]),
            ('Tỉnh khác', [('Huế', 1)]), ('Bài không ghi khu vực', [('Tất cả', 3), ('Trong nhóm TP.HCM', 3)])])
        self.assertEqual(self.ask('/posts', area='Huế')[1]['counts'], dict(want=1))

    def test_carries_what_was_read_and_later_answers_of_the_ai(self):
        text = 'Bán hồ 60x40x40 giá 500k Thủ Đức lh 0901234567'
        vague = 'Thanh lý em abcxyz 350 nha mọi người'
        self.add(('5', dict(text=text)), ('6', dict(text=vague)))
        self.pair()
        rows = {r['id']: r for r in self.ask('/posts')[1]['rows']}
        self.assertEqual((rows['5']['prices'], rows['5']['sizes'], rows['5']['places'], rows['5']['phones']),
                         (['500k'], ['60×40×40 cm'], ['Thủ Đức'], ['0901234567']))
        self.assertEqual(rows['6']['items'], [])
        Answers(self.root/'deep.sqlite').save(text_key(vague), '6', dict(kind='offer', items=[
            dict(name='em abcxyz', category='equipment', price_text='350', price_vnd=350000)]))
        row = {r['id']: r for r in self.ask('/posts')[1]['rows']}['6']
        self.assertEqual(row['items'], [dict(name='em abcxyz', note='', price='350k')])
        self.assertEqual((row['categories'], row['prices'], row['priceByAI']), (['equipment'], ['350k'], True))

    def test_cashbook_and_stock_follow_the_macs_rules(self):
        self.pair()
        file = self.root/'cashbook.sqlite'
        entry = lambda **more: dict(dict(action='create', day='2026-12-01', kind='out', category='Cá', name='Congo',
                                         qty='10', unit='con', price=20000, note=''), **more)
        self.assertEqual(self.ask('/cash'), (200, dict(rows=[])))
        self.assertEqual(self.ask('/cash', **entry())[0], 200)
        rows = self.ask('/cash', **entry(kind='in', day='2026-12-02', name='Mị', qty='2', price=80000))[1]['rows']
        self.assertEqual(rows, ledger(file, dict(action='list')))
        sale = rows[0]
        self.assertEqual(self.ask('/cash', **entry(price=0)), (400, dict(error='Thành tiền phải là số đồng nguyên từ 1 đến 1.000 tỷ.')))
        kept = self.ask('/stock')[1]
        self.assertEqual((kept['products'][0]['left'], [s['name'] for s in kept['unmatched']]), (10000, ['Mị']))
        self.assertEqual(self.ask('/stock', action='assign', id=sale['id'], revision=1, name='Congo')[1]['unmatched'], [])
        lot = kept['products'][0]['lots'][0]['uid']
        self.assertEqual(self.ask('/stock', action='loss', lot=lot, day='2026-12-02', qty='1', note='nấm')[1]['products'][0]['left'], 7000)
        self.assertEqual(self.ask('/stock', action='loss', lot=lot, day='2026-12-02', qty='8', note='')[0], 400)
        # The sale changed when it was matched, so an old copy of it can no longer be removed.
        self.assertEqual(self.ask('/cash', action='remove', id=sale['id'], revision=1)[0], 400)
        self.assertEqual(len(self.ask('/cash', action='remove', id=sale['id'], revision=2)[1]['rows']), 1)

    def test_deletes_a_post_then_a_whole_run(self):
        self.pair()
        self.assertEqual(self.ask('/posts')[1]['total'], 3)
        self.assertEqual(self.ask('/delete', ids=['1'])[0], 200)
        self.assertEqual(self.ask('/posts')[1]['total'], 2)
        state = self.ask('/storage')[1]
        self.assertEqual(state['posts'], 2)
        parts = [[p['key'], p['day']] for p in state['parts']]
        check = self.ask('/storage', action='check', parts=parts)[1]
        self.assertEqual(check['gone'], 2)
        self.assertEqual(self.ask('/storage', action='delete', parts=parts, rows=check['rows']+1)[0], 400)
        self.assertEqual(self.ask('/storage', action='delete', parts=parts, rows=check['rows'])[1]['posts'], 0)
        self.assertEqual(self.ask('/posts')[1]['total'], 0)

    def test_only_private_networks(self):
        self.assertTrue(nearby('192.168.1.4') and nearby('100.90.1.2'))
        self.assertFalse(nearby('8.8.8.8'))


if __name__ == '__main__':
    unittest.main()
