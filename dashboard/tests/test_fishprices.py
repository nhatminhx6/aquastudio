from unittest import TestCase

from aquaintel.fishprices import ANY, fish_quotes


def read(text, comments=None):
    return fish_quotes(dict(text=text, comments=[dict(text=c) for c in comments or []]))


def brief(text):
    return [(o['Nhóm'], o['Giá số'], o['Số lượng'], o['Đơn vị'], o['Size']) for o in read(text)]


class FishPrices(TestCase):
    def test_slang_amounts(self):
        for text, value in [('Ali thái 300k', 300_000), ('Ali 5OOk', 500_000), ('Ali 6.0.0', 600_000), ('Ali 3-0-0', 300_000),
                            ('Ali 1.1.0.0', 1_100_000), ('Ali 5 xị', 500_000), ('Ali 1xị5', 150_000), ('Ali 100xu', 100_000),
                            ('Ali 400 lúa', 400_000), ('Ali 2tr', 2_000_000), ('Ali 1đ1', 1_100_000), ('30 bé molly một trăm ka', 100_000),
                            ('PH lam 35cành', 35_000), ('Ali 300.000đ', 300_000)]:
            self.assertEqual([o['Giá số'] for o in read(text)], [value], text)

    def test_lot_and_unit_prices(self):
        row, = read('9 ali thái size 10 300k tân phú')
        self.assertEqual((row['Dòng'], row['Số lượng'], row['Đơn giá'], row['Size']), ('ali thái', 9, 33_333, '10'))
        self.assertEqual(brief('5 fila size 10+ 400/1\n60 con diếc lẻ 33/1 tất 30k/1'),
                         [('Hồng mi bóng đêm', 400_000, 1, 'con', '10+'), ('Cá diếc', 33_000, 1, 'con', '—'), ('Cá diếc', 30_000, 1, 'con', '—')])
        self.assertEqual(brief('23 kim cương (300)\n11 thần tiên (150)'),
                         [('Kim cương', 300_000, 23, 'con', '—'), ('Cá thần tiên', 150_000, 11, 'con', '—')])
        self.assertEqual(brief('Guppy Rồng xanh: 8 cặp 100'), [('Cá bảy màu', 100_000, 8, 'cặp', '—')])
        self.assertIsNone(read('Moly 5k q12')[0]['Đơn giá'])
        self.assertEqual(brief('oranda lụa :-3,5 >4 ngón 150\n-4,5>5 ngón 300')[1][:2], ('Oranda', 300_000))

    def test_price_on_a_later_line(self):
        self.assertEqual(brief('Share bé cá sấu hỏa tiễn size 23cm.\nCá khỏe.\nGiá anh em: 200k.'),
                         [('Cá sấu hỏa tiễn', 200_000, None, '', '23 cm')])
        self.assertEqual(brief('3 thạch mỹ nhân size 9cm, 3 bé 700k')[0][1:3], (700_000, 3))

    def test_several_fish_for_one_price(self):
        row, = read('Bay 2 bé la hán, tai tượng 300k')
        self.assertEqual((row['Nhóm'], row['Số lượng'], row['Đơn giá']), (ANY, 2, None))
        self.assertEqual([o['Đơn giá'] for o in read('Trừ 2 bé này củ sừng size 40cm:800K hồng vĩ size 37cm 400K')], [None, None])

    def test_a_price_is_never_given_to_the_wrong_goods(self):
        self.assertEqual(read('Cặp tambra sz 10\n- 3 cá mú xanh sz 12 200k'), [])
        self.assertEqual(len(read('bay hồng vỹ santic 350k\nhồ 533 + lọc bio kèm đèn 400k')), 1)
        self.assertEqual(read('Hồ đúc + đèn + lọc + cá két : 500'), [])

    def test_numbers_that_are_not_prices(self):
        for text in ['Ali 3xx', 'Ali 2@@', 'Ali 3@/1', 'Bóng đêm size 5-6-7', 'Fila indo\nBơi tại 134/38 Cầu Diễn',
                     'Molly platium\nCơ sở 1 : 295 Lý Thường Kiệt', 'Bay cặp bima quận 4 cũ', 'Agassizii Male 4cm Female 3-3.5cm',
                     'Fila sz13 bao nhiêu 600k hợp lý', 'Tìm fila 500k', 'Ali ship 30k', 'Ranchu tini 3k', 'Fila zalo 0399850829']:
            self.assertEqual(read(text), [], text)
        self.assertEqual(read('Molly 3-5k'), [])
        self.assertEqual([brief(t)[0][4] for t in ('Trê cọp sz 45 200k', 'Ali sz 78 200k')], ['45', '7-8'])
        self.assertEqual(brief('hồng vỹ 350k\nđèn s3pro')[0][4], '—')

    def test_comments_need_a_name_and_a_clear_amount(self):
        found = read('Tìm fila', ['Mình còn fila 2-3 25k', 'Neon vua 100', '50k đc k b', 'Hôm mình mua 5 fila giá 1tr'])
        self.assertEqual([(o['Nguồn'], o['Giá số']) for o in found], [('Bình luận', 25_000)])
