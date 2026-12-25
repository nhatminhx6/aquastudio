from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from aquaintel import leads, ui

NOW = 1_800_000_000
STAMP = '2027-01-15T07:00:00+00:00'


def post(ident, text, at=STAMP):
    return dict(id=ident, text=text, url='https://www.facebook.com/'+ident, published_at=at)


def find(buyer, *sellers, products=()):
    return leads.deals([post('b', buyer)]+[post(f's{i}', s) for i, s in enumerate(sellers)], products, NOW)


def names(buyer, *sellers):
    return [m['name'] for d in find(buyer, *sellers) for m in d['matches']]


def fish(name, left=5):
    return dict(name=name, unit='con', left=left*1000, lots=[dict(left=left*1000, each=40_000)])


class Leads(TestCase):
    def test_who_is_buying(self):
        for text in ['E tìm mái assi, fila kv hcm', 'Cần + Tambra sz 8 trở lên kv Sg', 'Sg când kiếm cặp tambra lf size 10 11', 'ae nào có fila ssvn sz 12 đẹp không',
                     'Tìm cá săn mồi thanh lý giá rẻ kv sài gòn', 'E thu Huyết + Bối + Hổ về trưng quán', 'Có ai thanh lý cá săn mồi quăn vào đây nha']:
            self.assertTrue(leads.wanted(text), text)
        for text in ['Dư bé lóc bông size 16 5 xị ai có nhã hứng nhắn e', 'Lại tìm nhà mới cho cặp bimac', 'Em cần TL hết cá này', 'Cần - 5 phi tần đỏ',
                     'Cần bay 2e rohani', 'Ae nào có video assi max sz', 'Thanh lý 5 fila']:
            self.assertFalse(leads.wanted(text), text)

    def test_size_and_place_must_agree(self):
        want = 'Cần + Tambra sz 8 trở lên kv Sg'
        deal, = find(want, 'Quận 6 cần trừ 2 em tambra size 8 9 300')
        self.assertTrue(deal['sure'])
        self.assertEqual((deal['want'], deal['zone'], deal['matches'][0]['each']), ('tambra từ 8 cm', 'Sài Gòn', 150_000))
        self.assertEqual(names(want, 'Q6 thanh lý tambra size 5 6'), [])
        self.assertEqual(names(want, 'Hà Nội thanh lý tambra size 9'), [])
        unknown, = find(want, 'Thanh lý tambra size 9')
        self.assertFalse(unknown['sure'])
        self.assertEqual(unknown['matches'][0]['ask'], ['khu vực'])

    def test_different_fish_of_one_group_do_not_match(self):
        self.assertEqual(names('Bình Dương cần + mi lem', 'Q8 thanh lý 5 fila size 8'), [])
        self.assertEqual(names('cần tìm 1 cặp bita', 'Trừ cặp Bima đón tết'), [])
        self.assertEqual(names('tìm fila sz 8,9', 'Thanh lý 3 mi đêm size 8'), ['mi đêm 8 cm'])

    def test_gear_and_swaps_are_not_fish_for_sale(self):
        self.assertEqual(names('Tìm fila', 'Thanh lý đèn nuôi fila 500k', 'Trừ 3 ap lai sz 8-9, có gl fila bù mạnh'), [])
        self.assertEqual(find('Bến cát tìm đèn chơi phi tần đỏ'), [])

    def test_old_posts_and_reposts(self):
        old = '2026-12-20T00:00:00+00:00'
        self.assertEqual(leads.deals([post('b', 'Tìm fila', old)], (), NOW), [])
        self.assertEqual(leads.deals([post('b', 'Tìm fila'), post('s', 'Thanh lý 5 fila', old)], (), NOW)[0]['matches'], [])
        self.assertEqual(len(leads.deals([post('b', 'Tìm fila sz 8'), post('c', 'tìm  fila sz 8')], (), NOW)), 1)

    def test_own_stock_comes_first_and_the_message_stays_honest(self):
        seller = 'Q6 thanh lý 5 fila size 8'
        deal, = find('Tìm fila size 8 kv sg', seller, products=[fish('Cá Fila'), fish('Neon'), fish('fila hết', 0)])
        self.assertEqual([m['own'] for m in deal['matches']], [True, False])
        self.assertIn('Bên em đang có Cá Fila', deal['message'])
        self.assertIn('xem lại size', deal['message'])      # The book holds no size.
        other, = find('Tìm fila size 8 kv sg', seller)
        self.assertNotIn('Bên em', other['message'])
        self.assertEqual(find('Tìm fila size 8 kv sg')[0]['message'], '')

    def test_bell_rings_once_per_new_deal(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'leads.sqlite'
            found = [dict(id='a', sure=True)]
            self.assertEqual(leads.unread(path), 0)
            leads.remember(path, found)
            self.assertEqual(leads.unread(path), 0)
            found += [dict(id='b', sure=True), dict(id='c', sure=False)]
            leads.remember(path, found)
            leads.remember(path, found)
            self.assertEqual(leads.unread(path), 1)
            self.assertEqual(leads.handle(path, dict(action='seen', ids=['b']), None), dict(unread=0))
            result = leads.handle(path, dict(action='mark', id='b', state='sent'), lambda: found)
            self.assertEqual([d['state'] for d in result['deals']], ['seen', 'sent', 'seen'])
            for body in (dict(action='x'), dict(action='mark', id='b', state='new'), dict(action='seen', ids='b')):
                self.assertRaises(ValueError, leads.handle, path, body, lambda: found)

    def test_requests_count_as_buying_in_the_data_tab(self):
        with TemporaryDirectory() as tmp, mock.patch.object(ui, 'BASE', Path(tmp)/'ui'):
            row, = ui.classify_rows([dict(id='1', text='E tìm mái assi kv hcm')])
        self.assertEqual(row['classification']['intents'], ['buy'])
