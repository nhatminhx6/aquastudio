import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from aquaintel import ui
from aquaintel.__main__ import Store
from aquaintel.classification import ClassificationStore, content_key
from aquaintel.native import EmbeddedJob
from aquaintel.refine import VERSION, clean, refine


def facts(text):
    return refine(dict(id='1', text=text))['facts']


def values(text):
    return [p['value']//1000 for p in facts(text)['prices']]


class Clean(TestCase):
    def test_noise_goes_and_words_stay(self):
        self.assertEqual(clean('𝐁𝐎𝐗 dưỡng  cá \n\n\n\nc\u200bòn hàng Ẩn bớt'), 'BOX dưỡng cá\n\ncòn hàng')
        self.assertEqual(clean('Đẹp quá… ½ giá m² ẩn bớt đi'), 'Đẹp quá… ½ giá m² ẩn bớt đi')
        self.assertIsNone(clean(None))

    def test_original_is_kept_once_and_a_second_run_changes_nothing(self):
        first = refine(dict(id='1', text='Bán hồ 633 giá 200k Ẩn bớt'))
        self.assertEqual((first['text'], first['raw_text']), ('Bán hồ 633 giá 200k', 'Bán hồ 633 giá 200k Ẩn bớt'))
        self.assertEqual(refine(first), first)
        self.assertNotIn('raw_text', refine(dict(id='1', text='Bán hồ')))
        self.assertNotIn('text', refine(dict(id='1')))

    def test_old_facts_are_read_again(self):
        row = refine(dict(id='1', text='Bán hồ 633 giá 200k', facts=dict(v='old', prices=[])))
        self.assertEqual((row['facts']['v'], len(row['facts']['prices'])), (VERSION, 1))


class Facts(TestCase):
    def test_prices_as_sellers_write_them(self):
        for text, expected in (
                ('Bán hồ giá chỉ 2tr450k', [2450]), ('Thanh lý bộ hồ 1trieu7tặng luôn cá', [1700]), ('Thanh lý hồ 4 củ', [4000]), ('Bán sen tiger 3.0.k/10 ngọn', [30]),
                ('Thanh lý hồ 6.0.0', [600]), ('Bán cá lấy 7xị5', [750]), ('Sứ củ sen lúa chỉ 78.000', [78]), ('Bán lọc lúa: 1.100.000', [1100]),
                ('Bán lá khô 25/ túi', [25]), ('Thanh lý solar 92\n=350 Q6', [350]), ('Thanh lý chân hồ 6oolua', [600]), ('Bán yl ép 70-80k/bé', [70]),
                ('Thanh lý:\n1- hồ đúc 50-33-33 : 60\n2- chân treo đèn: 100\n3- lọc váng JY 03: 50\n4- double tab: 40/bộ', [60, 100, 50, 40]),
                ('Thanh lý:\nĐèn neo helios 300\nLọc thùng 350\nVan mufan 900', [300, 350, 900])):
            with self.subTest(text):
                self.assertEqual(values(text), expected)

    def test_other_numbers_are_not_prices(self):
        for text in ('Thanh lý hồ cá, địa chỉ 524 Phạm Thế Hiển', 'Bán hồ ngày 14/11', 'Bán 2 lũa set bể', 'Bán lọc tràn 4 ngăn', 'Bán bơm Baoyu 6000', 'Bán hồ cũ 2 cũ',
                     'Lũa hợp bể 120 mời ace', 'Bán hồ 644, phí ship 50k', 'Zalo 0583904238 bán hồ', 'Bán fila size 9-10', 'Bán chậu, giá tại vườn 58/33c Tân Lập 1', 'Bán matrix chỉ còn 1tr3xx', 'Cây này giá 300k đúng không mọi người?'):
            with self.subTest(text):
                self.assertEqual(values(text), [])

    def test_hidden_price_is_named_not_guessed(self):
        found = facts('Bán kết 4xx 1 con')
        self.assertEqual((found['prices'], found['issues']), ([], ['hidden_price']))

    def test_tank_sizes_in_centimetres(self):
        for text, expected in (('Bán hồ 1m2x50x40', (120, 50, 40)), ('Hồ 644 còn đẹp', (60, 40, 40)), ('Hồ dài 80cm cao 40cm rộng 45cm', (80, 45, 40)),
                               ('Hồ 1.2x50x50', (120, 50, 50)), ('Hồ cubic 35', (35, 35, 35)), ('Hồ d60 r30 c40', (60, 30, 40)), ('Hồ 1,7m x 1,2m x 80 cm', (170, 120, 80))):
            with self.subTest(text):
                self.assertEqual([tuple(s.values()) for s in facts(text)['sizes']], [expected])
        for text in ('Bán đèn 644k', 'Sứ 25*8cm', 'Gọi 0906.094.894'):
            self.assertEqual(facts(text)['sizes'], [], text)

    def test_contact_and_place(self):
        for text, phone in (('lh záloo 09 tám sáu 11 ba ba năm không', '0986113350'), ('lh 0974hai64467', '0974264467'), ('O9o918o844 Tân Bình', '0909180844')):
            self.assertEqual(facts(text)['phones'], [phone])
        self.assertEqual(facts('Bán hồ ở Gò Vấp hoặc Q12')['places'], ['Gò Vấp', 'Quận 12'])
        self.assertEqual(facts('Hết như hình quận 6.0792812579')['places'], ['Quận 6'])


class Entrances(TestCase):
    def test_store_saves_the_refined_post(self):
        with TemporaryDirectory() as tmp:
            store = Store(Path(tmp))
            store.add(dict(id='1', text='Bán hồ 644 giá 450k Ẩn bớt'))
            store.refresh(dict(id='1', text=None))
            store.export()
            row, = json.loads((Path(tmp)/'posts.json').read_text())
            store.refresh(dict(id='1', text='Bán hồ 644 giá 400k'))
            store.export()
            later, = json.loads((Path(tmp)/'posts.json').read_text())
            store.db.close()
        self.assertEqual((row['text'], row['facts']['prices'][0]['value']), ('Bán hồ 644 giá 450k', 450_000))
        self.assertEqual(later['facts']['prices'][0]['value'], 400_000)
        self.assertNotIn('raw_text', later)

    def test_scan_cleans_before_alerts_and_saving(self):
        with TemporaryDirectory() as tmp:
            job, heard = EmbeddedJob(Path(tmp)/'ui'), []
            job.on_rows = heard.extend
            job.start(dict(url='https://www.facebook.com/groups/demo/', limit=9, comments=False))
            job.batch(dict(token=job.poll()['token'], rows=[dict(id='1', text='Bán 𝐡𝐨̂̀ 633 giá 2tr450k Ẩn bớt')]))
            row, = job.rows()
        self.assertEqual((heard[0]['text'], row['text']), ('Bán hồ 633 giá 2tr450k',)*2)
        self.assertEqual(row['facts']['prices'][0]['value'], 2_450_000)

    def test_hand_label_survives_cleaning(self):
        with TemporaryDirectory() as tmp:
            store, raw = ClassificationStore(Path(tmp)/'c.sqlite'), dict(id='1', text='Bán hồ Ẩn bớt')
            store.save(raw, dict(categories=['plants'], intents=['sell']))
            row = refine(raw)
            self.assertNotEqual(content_key(row), content_key(raw))
            self.assertEqual(store.enrich([row])[0]['classification']['categories'], ['plants'])

    def test_older_archives_are_refined_when_read(self):
        with TemporaryDirectory() as tmp, mock.patch.object(ui, 'BASE', Path(tmp)/'ui'):
            row, = ui.classify_rows([dict(id='1', text='Thanh lý hồ 4 củ Ẩn bớt')])
        self.assertEqual((row['text'], row['prices']), ('Thanh lý hồ 4 củ', ['4tr']))
