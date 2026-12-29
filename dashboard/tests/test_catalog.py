import json
import types
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aquaintel import catalog
from aquaintel.suppliers import FISH, WHOLESALE, add, deepen, find, opened, pages_of, saved, study

HOME = 'https://a.vn/'


def shop(name, price, stock='InStock', extra=''):
    data = {'@graph': [{'@type': 'WebPage'}, {'@type': 'Product', 'name': name, 'offers': [{'@type': 'Offer', 'availability': 'https://schema.org/'+stock,
            'priceSpecification': [{'price': str(price), 'priceCurrency': 'VND'},
                                   {'price': str(price+5000), 'priceCurrency': 'VND', 'priceType': 'https://schema.org/ListPrice'}]}]}]}
    return f'<h1>{name}</h1><script type="application/ld+json">{json.dumps(data)}</script><p>{extra}</p>'


SITE = {
    HOME: '<p>Trại cá cảnh</p><a href="/lien-he">Liên hệ</a><a href="/nguon-nhap-si">Sỉ</a>',
    HOME+'robots.txt': 'User-agent: *\nDisallow: /san-pham/ca-pleco-cam/\nSitemap: https://a.vn/map.xml',
    HOME+'map.xml': '<sitemapindex><loc>https://a.vn/post-sitemap.xml</loc><loc>https://a.vn/product-sitemap.xml</loc></sitemapindex>',
    HOME+'product-sitemap.xml': '<urlset>'+''.join(f'<loc>https://a.vn/{u}</loc>' for u in (
        'san-pham/ca-hong-mi/', 'san-pham/ca-hong-mi-an-do/', 'san-pham/congo-tetra', 'san-pham/thuc-an-ca-neon', 'san-pham/ca-pleco-cam/',
        'danh-muc/ca-phuong-hoang/', 'anh/pleco.webp', 'san-pham/may-loc'))+'<loc>https://khac.vn/congo-tetra</loc></urlset>',
    HOME+'san-pham/ca-hong-mi/': shop('Cá Hồng Mi', 4000, extra='Tên gọi khác: Kiếm Koi'),
    HOME+'san-pham/ca-hong-mi-an-do/': shop('Cá Hồng Mi Ấn Độ', 45000),
    HOME+'san-pham/congo-tetra': shop('Congo Tetra', 90000, 'OutOfStock'),
    HOME+'danh-muc/ca-phuong-hoang/': '<a href="/san-pham/phuong-hoang-lam">x</a><a href="/may-loc">y</a>',
    HOME+'san-pham/phuong-hoang-lam': shop('Phượng Hoàng Lam', 10000),
    HOME+'nguon-nhap-si': '<p>Giá sỉ cho cửa hàng</p><p>Đơn tối thiểu 50 con mỗi loại</p>',
    HOME+'lien-he': '<p>Gọi 0983 110 567</p>',
}


class CatalogTest(unittest.TestCase):
    def fetch(self, url):
        self.asked.append(url)
        if url not in SITE:
            raise ValueError('Web trả lỗi 404.')
        return url, SITE[url]

    def setUp(self):
        self.asked = []
        self.db = opened(':memory:')
        self.addCleanup(self.db.close)

    def test_explores_only_what_matters(self):
        found = deepen(HOME, self.fetch, 0)
        self.assertEqual([(g['fish'], g['price'], g['stock']) for g in found['goods']],
                         [('Congo tetra', 90000, False), ('Hồng mi Ấn Độ', 45000, True), ('Phượng hoàng', 10000, True)])
        self.assertEqual(found['proof'], 'giá sỉ cho cửa hàng')
        self.assertEqual(found['proof_url'], HOME+'nguon-nhap-si')
        self.assertEqual(found['least'], 'đơn tối thiểu 50 con mỗi loại')
        self.assertEqual(found['phones'], ['0983110567'])
        self.assertEqual(found['missed'], 0)
        for never in ('ca-pleco-cam', 'thuc-an', 'may-loc', 'khac.vn', 'post-sitemap', 'webp'):
            self.assertFalse([u for u in self.asked if never in u], never)

    def test_names(self):
        self.assertEqual(catalog.wanted('phuong hoang', FISH), 'Phượng hoàng')
        self.assertIsNone(catalog.wanted('Tetra-Kg (100g/túi)', FISH))
        self.assertIsNone(catalog.wanted('Thức ăn cá neon', FISH))
        self.assertEqual(catalog.wanted('Cá neon cam', FISH), 'Tetra khác')

    def test_an_old_node_is_passed_over(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            for place, version in (('bin', '18.12.1'), ('.nvm/versions/node/v9.1.0/bin', '9.1.0'), ('.nvm/versions/node/v24.1.0/bin', '24.1.0'),
                                   ('.nvm/versions/node/v20.1.0/bin', '20.1.0')):
                (home/place).mkdir(parents=True)
                (home/place/'node').write_text(f'#!/bin/sh\necho v{version}\n')
                (home/place/'node').chmod(0o755)
            real = Path.glob
            with patch.dict('os.environ', PATH=str(home/'bin')), \
                    patch('os.access', side_effect=lambda p, m: str(p).startswith(folder) and Path(p).is_file()), \
                    patch.object(Path, 'glob', lambda self, p: real(self, p) if str(self).startswith(folder) else iter(())):
                self.assertEqual(catalog.newest_node(home), str(home/'.nvm/versions/node/v24.1.0/bin/node'))
                self.assertIsNone(catalog.newest_node(home, least=30))

    def test_quote_keeps_whole_words(self):
        text = 'dòng trước\n'+'mot '*40+'gia si '+'hai '*40+'\ndòng sau'
        start = text.index('gia si')
        said = catalog.quote(text, start, start+6)
        self.assertTrue(said.startswith('…mot') and said.endswith('hai…') and 'dòng' not in said, said)
        self.assertEqual(catalog.quote('a\ncó giá sỉ\nb', 5, 11), 'có giá sỉ')

    def test_limits(self):
        with patch.object(catalog, 'PER_SITE', 3):
            found = deepen(HOME, self.fetch, 0)
        self.assertEqual(found['opened'], 3)
        self.assertGreater(found['left'], 0)

    def test_prices(self):
        self.assertEqual([catalog.money(v) for v in ('45000', '60000.0', '130.000', '1.250.000', '', 'Liên hệ', None)],
                         [45000, 60000, 130000, 1250000, None, None, None])
        odoo = '<h1 itemprop="name">Cá Hồng Mi Ấn Độ</h1><span itemprop="price" style="display:none;">60000.0</span><span itemprop="priceCurrency">VND</span>'
        self.assertEqual(catalog.product(odoo), dict(name='Cá Hồng Mi Ấn Độ', price=60000, top=None, stock=None))
        sapo = '<h1>Congo</h1><meta property="og:price:amount" content="130.000"><link itemprop="availability" href="http://schema.org/OutOfStock">'
        self.assertEqual(catalog.product(sapo)['stock'], False)
        self.assertEqual(catalog.product(sapo)['price'], 130000)
        self.assertIsNone(catalog.product('<h1>Congo</h1><p>chỉ 90k</p>'))
        self.assertIsNone(catalog.product('<h1>Congo</h1><meta property="og:price:amount" content="5"><meta property="og:price:currency" content="USD">'))
        sizes = '<script type="application/ld+json">{"@type":"Product","name":"Pleco","offers":{"@type":"AggregateOffer","lowPrice":"30000","highPrice":"50000","priceCurrency":"VND"}}</script>'
        self.assertEqual((catalog.product(sizes)['price'], catalog.product(sizes)['top']), (30000, 50000))

    def test_facebook_addresses(self):
        same = 'https://www.facebook.com/traicaa/'
        for url in ('https://facebook.com/traicaa', 'http://m.facebook.com/traicaa/?ref=x', 'https://www.facebook.com/pg/traicaa/'):
            self.assertEqual(catalog.facebook_page(url), same)
        self.assertEqual(catalog.facebook_page('https://www.facebook.com/profile.php?id=100012345&x=1'), 'https://www.facebook.com/profile.php?id=100012345')
        for url in ('https://www.facebook.com/groups/1', 'https://www.facebook.com/a/posts/1', 'https://www.facebook.com/sharer/sharer.php?u=1',
                    'https://facebook.com.evil.vn/a', 'https://www.facebook.com/', 'javascript:x'):
            self.assertIsNone(catalog.facebook_page(url), url)

    def test_page_facts(self):
        row = dict(name='Trại A', about='Giới thiệu\nChuyên bán sỉ cá cảnh\n033 212 7582', posts=[
            dict(text='Congo về sll', published_at='2026-12-20T01:00:00Z'), dict(text='', published_at='2026-12-28T01:00:00Z')])
        facts = catalog.page_facts(row, FISH, WHOLESALE)
        self.assertEqual(facts, dict(name='Trại A', phones=['0332127582'], proof='chuyên bán sỉ cá cảnh', fish=['Congo tetra'],
                                     last_post='2026-12-28T01:00:00Z', posts=1))

    def test_facebook_stops_and_keeps_what_it_has(self):
        def run(command, **_):
            self.assertEqual(len(json.loads(command[-1])), catalog.PAGES)
            return types.SimpleNamespace(stdout='{"url":"u0","name":"A"}\nrác\n{"url":"lạ"}\n', stderr='Facebook yêu cầu đăng nhập, đã dừng đọc Page.\n')
        found, why = catalog.facebook([f'u{n}' for n in range(30)], run)
        self.assertEqual(list(found), ['u0'])
        self.assertIn('đăng nhập', why)

    def test_study_then_find_again(self):
        def home(url):
            return dict(url=HOME, name='A', wholesale=False, proof='', phones=[], fish=[], facebook='https://www.facebook.com/traicaa/')
        add(self.db, 'https://a.vn/x', home)
        add(self.db, 'https://facebook.com/rieng')
        with self.assertRaises(ValueError):
            add(self.db, 'https://www.facebook.com/groups/1')
        asked = []

        def facebook(urls):
            asked.extend(urls)
            return {urls[0]: dict(url=urls[0], name='P', about='', posts=[])}, ''
        self.assertEqual(study(self.db, deepen=lambda url: deepen(url, self.fetch, 0), facebook=facebook, say=lambda *_: None), [])
        self.assertEqual(sorted(asked), ['https://www.facebook.com/rieng/', 'https://www.facebook.com/traicaa/'])
        self.assertEqual(sum(bool(p.get('name')) for p in pages_of(self.db).values()), 1)
        site = saved(self.db)[0]
        self.assertTrue(site['wholesale'])
        self.assertEqual(len(site['goods']), 3)
        # A later search reads only the home page and must not lose this.
        with patch('aquaintel.suppliers.SEEDS', ()):
            find(self.db, {}, visit=home, say=lambda *_: None)
        self.assertEqual(saved(self.db)[0], site)


if __name__ == '__main__':
    unittest.main()
