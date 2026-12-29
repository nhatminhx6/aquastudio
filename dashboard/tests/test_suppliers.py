import contextlib
import io
import json
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aquaintel import suppliers
from aquaintel.suppliers import Stop, find, opened, own_site, public, read, saved, spend, visit

FARM = '''<html><head><title>Trại Cá A</title><style>bán sỉ</style></head><body><h1>Trại cá cảnh A</h1>
<p>Chuyên cung cấp sỉ lẻ các loại cá kiểng</p><script>var a="pleco";</script>
<a href="tel:+84 903 111 222">Gọi</a> Hotline 0983.110.567
<a href="https://www.facebook.com/sharer/sharer.php?u=x">Chia sẻ</a><a href="https://www.facebook.com/traicaa">Page</a>
<li>Cá Hồng Mi Ấn Độ</li><li>Cá Phượng Hoàng Lam</li></body></html>'''


def site(url, wholesale=True):
    return dict(url=url, name=url, wholesale=wholesale, proof='', phones=[], fish=[], facebook='')


class SuppliersTest(unittest.TestCase):
    def setUp(self):
        self.db = opened(':memory:')
        self.addCleanup(self.db.close)

    def run_find(self, **options):
        options = {'visit': lambda url: site(url), 'say': lambda *_: None, 'pause': 0, **options}
        return find(self.db, options.pop('keys', {}), **options)

    def test_reads_what_the_site_says(self):
        farm = read('https://a.vn/', FARM)
        self.assertTrue(farm['wholesale'])
        self.assertEqual(farm['proof'], 'chuyên cung cấp sỉ lẻ các loại cá kiểng')
        self.assertEqual(farm['phones'], ['0983110567', '0903111222'])
        self.assertEqual(farm['fish'], ['Hồng mi Ấn Độ', 'Phượng hoàng'])
        self.assertEqual(farm['facebook'], 'https://www.facebook.com/traicaa/')

    def test_no_claim_without_words(self):
        shop = read('https://b.vn/', '<title>B</title><p>Cá cảnh đẹp</p><p>Shop cá cảnh, bác sĩ cá</p>')
        self.assertFalse(shop['wholesale'])
        self.assertEqual(shop['proof'], '')
        self.assertIsNone(read('https://c.vn/', '<title>Bán sỉ quần áo</title><p>giá sỉ</p>'))

    def test_swordtail_is_not_a_denison_barb(self):
        def fish(name):
            return read('https://a.vn/', f'<p>cá cảnh</p><p>cá cảnh</p><p>{name}</p>')['fish']
        self.assertEqual(fish('Cá Hồng Mi Koi'), [])
        # Names met on real sites.
        self.assertEqual(fish('Cá Hồng Mi Đỏ Trắng - Sword Koi'), [])
        self.assertEqual(fish("Hồng My Gold - Golden Denison'S Barb"), ['Hồng mi Ấn Độ'])
        self.assertEqual(fish('Cá Phượng Hoàng Peru Đỏ'), [])
        self.assertEqual(fish('Cá Tỳ Bà Bướm'), [])
        self.assertEqual(fish('Cá Hồng Mi'), ['Hồng mi (chưa rõ loại)'])
        self.assertEqual(fish('Hồng my bóng đêm fila'), ['Hồng mi bóng đêm'])
        self.assertEqual(fish('Cá Red Cherry Tetra'), ['Red cherry tetra'])
        self.assertEqual(fish('Cá Congo Tetra'), ['Congo tetra'])

    def test_own_site(self):
        self.assertEqual(own_site('https://www.a.vn/san-pham/x?y=1'), 'https://www.a.vn/')
        for url in ('https://m.facebook.com/a', 'https://shopee.vn/a', 'javascript:x', '', 'https://localhost/'):
            self.assertIsNone(own_site(url))

    def test_private_addresses_are_refused(self):
        for url in ('http://127.0.0.1/', 'http://192.168.1.1/', 'http://[::1]/', 'file:///etc/passwd', 'https://a:b@example.com/', 'https://example.com:8768/'):
            with self.assertRaises(ValueError):
                public(url)

    def test_robots(self):
        def fetch(url):
            return url, 'User-agent: *\nDisallow: /' if url.endswith('robots.txt') else FARM
        with self.assertRaises(ValueError):
            visit('https://a.vn/', fetch)

    def test_maps_pages_and_privacy(self):
        asked = []

        def maps(words, key, page=None):
            asked.append((words, page))
            if words != 'trại cá cảnh':
                return {}
            if page:
                return {'places': [{'id': 'P2', 'displayName': {'text': 'Vựa Hai'}, 'nationalPhoneNumber': '0911 222 333'},
                                   {'id': 'P3', 'websiteUri': 'https://facebook.com/ba'},
                                   {'id': 'P4', 'businessStatus': 'CLOSED_PERMANENTLY'}]}
            return {'places': [{'id': 'P1', 'websiteUri': 'https://trai-moi.vn/gioi-thieu'}], 'nextPageToken': 'T'}
        sites, bare, problems = self.run_find(keys={'maps': 'k'}, maps=maps)
        self.assertEqual(asked[:2], [('trại cá cảnh', None), ('trại cá cảnh', 'T')])
        self.assertIn('https://trai-moi.vn/', [s['url'] for s in sites])
        self.assertEqual([p['name'] for p in bare], ['Vựa Hai', ''])
        self.assertEqual(problems, [])
        # Google allows keeping the id only.
        kept = '\n'.join(self.db.iterdump())
        self.assertIn('P2', kept)
        self.assertNotIn('Vựa Hai', kept)
        self.assertNotIn('0911 222 333', kept)

    def test_new_only_once_and_one_site_failing(self):
        def web(words, key):
            return ['https://moi.vn/a', 'https://www.moi.vn/b', 'https://hong.vn/', 'https://shopee.vn/x']

        def look(url):
            if 'hong.vn' in url:
                raise ValueError('Không mở được web.')
            return site(url)
        first, _, problems = self.run_find(keys={'web': 'k'}, web=web, visit=look)
        self.assertEqual(problems, ['hong.vn: Không mở được web.'])
        self.assertEqual(sum('moi.vn' in s['url'] for s in first), 1)
        self.assertTrue(all(s['new'] for s in first))
        second, _, _ = self.run_find(visit=look)
        self.assertEqual(len(second), len(first))
        self.assertFalse(any(s['new'] for s in second))
        self.assertEqual(len(saved(self.db)), len(first))

    def test_monthly_limit(self):
        with patch.object(suppliers, 'MONTHLY', 2):
            spend(self.db, 'maps')
            spend(self.db, 'maps')
            spend(self.db, 'web')
            with self.assertRaises(Stop):
                spend(self.db, 'maps')
            calls = []
            sites, _, problems = self.run_find(keys={'maps': 'k'}, maps=lambda *a: calls.append(a))
            self.assertEqual(calls, [])
            self.assertEqual(len(problems), 1)
            self.assertTrue(sites)

    def test_key_and_client_mac(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ', clear=False) as env:
            for name in suppliers.KEYS.values():
                env.pop(name, None)
            root = Path(tmp)
            suppliers.save_key(root, 'maps', 'x'*30)
            suppliers.save_key(root, 'web', 'y'*30)
            self.assertEqual(suppliers.keys_of(root), {'maps': 'x'*30, 'web': 'y'*30})
            self.assertEqual(stat.S_IMODE(suppliers.key_file(root).stat().st_mode), 0o600)
            (root/'.aquaintel/mini.json').write_text(json.dumps({}))
            with contextlib.redirect_stderr(io.StringIO()) as said:
                self.assertEqual(suppliers.main(['find'], root), 1)
            self.assertIn('Mac mini', said.getvalue())
            self.assertFalse((root/'data').exists())


if __name__ == '__main__':
    unittest.main()
