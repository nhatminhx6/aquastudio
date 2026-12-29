import contextlib
import io
import unittest
from datetime import datetime, timezone

from aquaintel.merging import number, suppliers, title
from aquaintel.suppliers import FISH, grouped, opened, put, show, unknown_only

NOW = datetime(2026, 12, 29, tzinfo=timezone.utc)
FB = 'https://www.facebook.com/'


def site(url, phones=(), **more):
    return dict(dict(url=url, name=url, wholesale=False, proof='', phones=list(phones), fish=['Congo tetra'], facebook='', first='2026-12-01',
                     read_on='2026-12-29', goods=[]), **more)


def page(name, phones=(), **more):
    return dict(dict(url=FB+name+'/', name=name, phones=list(phones), proof='', fish=['Congo tetra'], last_post='2026-12-20T00:00:00.000Z', posts=1,
                     first='2026-12-02'), **more)


def good(name, price, fish='Congo tetra', stock=True):
    return dict(name=name, price=price, top=None, stock=stock, fish=fish, url='u')


def group(sites, pages=()):
    return suppliers(sites, pages, tuple(FISH), NOW)


class MergingTest(unittest.TestCase):
    def test_same_phone_is_one_supplier(self):
        found = group([site('https://a.vn/', ['0903111222', '0983110567'], goods=[good('Congo', 60000)]),
                       site('https://b.vn/', ['0983110567'], wholesale=True, proof='giá sỉ', goods=[good('CONGO', 60000), good('Congo', 80000)], first='2026-11-01'),
                       site('https://c.vn/', ['0911111111'])], [page('traib', ['+84 983 110 567'])])
        self.assertEqual(len(found), 2)
        first = found[0]
        self.assertEqual(first['sites'], ['https://a.vn/', 'https://b.vn/'])
        self.assertEqual(first['name'], 'traib')
        self.assertEqual(first['key'], 'https://b.vn/')
        self.assertTrue(first['wholesale'])
        self.assertEqual(first['phones'], ['0983110567', '0903111222'])
        self.assertEqual([g['price'] for g in first['goods']], [60000, 80000])

    def test_chain_and_linked_page(self):
        # a and c share nothing, b ties them. The Page has no number but a links to it.
        found = group([site('https://a.vn/', ['0901'+'0'*6], facebook=FB+'p/'), site('https://c.vn/', ['0902'+'0'*6]),
                       site('https://b.vn/', ['0901'+'0'*6, '0902'+'0'*6])], [page('p')])
        self.assertEqual(len(found), 1)

    def test_no_phone_never_joins(self):
        self.assertEqual(len(group([site('https://a.vn/'), site('https://b.vn/')])), 2)

    def test_number_of_a_web_builder(self):
        self.assertEqual(len(group([site(f'https://a{n}.vn/', ['0900000000', f'090000000{n}']) for n in range(1, 8)])), 7)

    def test_hidden_with_reason(self):
        def why(sites=(), pages=()):
            return group(sites, pages)[0]['hidden']
        old = '2026-01-01T00:00:00.000Z'
        self.assertIn('số điện thoại', why([site('https://a.vn/')]))
        self.assertIn('6 tháng', why(pages=[page('p', ['0983110567'], last_post=old)]))
        self.assertIn('không ghi bán sỉ', why([site('https://a.vn/', ['0983110567'], fish=['Tetra khác'])]))
        # A website, an unknown date, wholesale words or an unread page keep it in view.
        self.assertEqual(why([site('https://a.vn/', ['0983110567'])], [page('p', ['0983110567'], last_post=old)]), '')
        self.assertEqual(why(pages=[page('p', ['0983110567'], last_post='')]), '')
        self.assertEqual(why([site('https://a.vn/', ['0983110567'], fish=[], wholesale=True)]), '')
        self.assertEqual(why(pages=[dict(url=FB+'p/', first='2026-12-01')]), '')

    def test_order(self):
        found = group([site('https://hoi.vn/', ['0900000001']), site('https://het.vn/', ['0900000002'], wholesale=True, goods=[good('C', 1, stock=False)]),
                       site('https://con.vn/', ['0900000003'], wholesale=True, goods=[good('C', 1)]), site('https://an.vn/', wholesale=True)])
        self.assertEqual([s['name'] for s in found], ['https://con.vn/', 'https://het.vn/', 'https://hoi.vn/', 'https://an.vn/'])

    def test_names_and_numbers(self):
        self.assertEqual(title('Trang Chủ - Châu Tống Fish Farm'), 'Châu Tống Fish Farm')
        self.assertEqual(title('Trang chủ'), 'Trang chủ')
        self.assertEqual({number(n) for n in ('+84 983 278 508', '0983.278.508', '84983278508')}, {'0983278508'})
        self.assertEqual(number('0841234567'), '0841234567')

    def test_store_and_print(self):
        db = opened(':memory:')
        self.addCleanup(db.close)
        put(db, 'sites', 'a.vn', site('https://a.vn/', ['0983110567'], wholesale=True, proof='giá sỉ'))
        put(db, 'sites', 'b.vn', site('https://b.vn/'))
        put(db, 'pages', FB+'p/', page('Trại P', ['0983110567']))
        before = list(db.iterdump())
        found = grouped(db)
        self.assertEqual(before, list(db.iterdump()))
        with contextlib.redirect_stdout(io.StringIO()) as said:
            show(found, new=['https://a.vn/'])
        self.assertIn('[MỚI] Trại P', said.getvalue())
        self.assertIn('Đang ẩn 1 mối', said.getvalue())
        self.assertNotIn('Web: https://b.vn/', said.getvalue())
        places = [dict(phone='0983 110 567'), dict(phone='0911 222 333'), dict(phone='')]
        self.assertEqual(unknown_only(places, found), places[1:])


if __name__ == '__main__':
    unittest.main()
