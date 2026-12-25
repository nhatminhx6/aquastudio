from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from aquaintel.classification import classify, ClassificationStore, offer_category
from aquaintel.ui import classify_rows

class ClassificationTest(TestCase):
    def test_examples(self):
        for text,cat in [
            ('Cần đổi lọc bio sang đèn s3 hoặc bán luôn','equipment'),
            ('Ranchu tini -oranda 3k.Shipp code','fish'),
            ('Cần bay - bình C02 nhôm 1.5','equipment'),
            ('Mị nương hàng mới khai thác','plants'),
            ('Nerita vàng mini','invertebrates'),
            ('Matrix pond sẵn hàng','materials'),
            ('Trùng huyết đông lạnh','consumables'),
            ('f\u200dila đẹp sẵn tại nhà','fish'),
            ('Krisna u11.12','fish'),
            ('Chưa có thông tin sản phẩm','unknown'),
        ]:
            self.assertIn(cat,classify({'text':text})['categories'],text)
        label=classify({'text':'Bán Congo 100k\nLọc bio 200k'})
        self.assertEqual(set(label['categories']),{'fish','equipment'})
        self.assertIn('sell',label['intents'])
        self.assertIn('buy',classify({'text':'Cần mua Fila'})['intents'])
        self.assertIn('exchange',classify({'text':'Cần đổi lọc bio sang đèn S3'})['intents'])
    def test_manual_persistence_and_content_changes(self):
        with TemporaryDirectory() as tmp:
            store=ClassificationStore(Path(tmp)/'classification.sqlite')
            row={'id':'1','text':'Món hàng không rõ'}
            self.assertEqual(store.enrich([row])[0]['classification']['categories'],['unknown'])
            correction={'categories':['plants'],'intents':['sell'],'entities':[{'category':'plants','name':'Cây mới'}]}
            store.save(row,correction)
            self.assertEqual(ClassificationStore(store.path).enrich([row])[0]['classification']['method'],'manual')
            duplicate={'id':'2','text':row['text']}
            self.assertEqual(store.enrich([duplicate])[0]['classification']['method'],'manual_reuse')
            changed={'id':'1','text':'Congo 120k'}
            self.assertEqual(store.enrich([changed])[0]['classification']['categories'],['fish'])
            self.assertEqual(store.reset(row)['method'],'local')
            with self.assertRaises(ValueError):store.save(row,dict(correction,categories=['invalid']))
    def test_mixed_offers(self):
        with TemporaryDirectory() as tmp,patch('aquaintel.ui.BASE',Path(tmp)/'ui'):
            rows=classify_rows([dict(id='1',text='Congo 100k\nLọc bio 200k')])
            self.assertEqual(rows[0]['classification']['categories'],['fish','equipment'])
            self.assertTrue(any(o['category']=='fish' and o['Giá gốc']=='100k' for o in rows[0]['offers']))
            self.assertFalse(any(o['Giá gốc']=='200k' and o['category']=='fish' for o in rows[0]['offers']))
            self.assertEqual(offer_category({'Dòng':'Hồ kính','Dòng ghi giá':'Hồ kính 450k'}),'tanks')
    def test_ai_adapter_is_explicit_and_redacts_contact(self):
        import json, io
        from aquaintel.classification.ai import classify_ai
        payload={'categories':['fish'],'intents':['sell'],'entities':[{'category':'fish','name':'Congo','evidence':'Congo'}]}
        response=io.BytesIO(json.dumps({'choices':[{'message':{'content':json.dumps(payload)}}]}).encode())
        with patch('aquaintel.classification.ai.urlopen',return_value=response) as call:
            result=classify_ai({'text':'Congo 100k 0912345678 https://example.org','comments':[{'text':'PRIVATE COMMENT'}]},'test-key')
            req=call.call_args.args[0]
            body=json.loads(req.data)
            content=body['messages'][-1]['content']
            self.assertIn('Congo',content)
            self.assertNotIn('0912345678',content)
            self.assertNotIn('example.org',content)
            self.assertNotIn('PRIVATE COMMENT',content)
            self.assertEqual(result['method'],'ai')

    def test_product_context_and_homonyms(self):
        cases = [
            ('Lũa kim sa tùng nguyên khối cầu vồng hợp bể 1m6', 'materials'),
            ('Lọc có sẵn, van PVC, cần tư vấn thêm', 'equipment'),
            ('Đèn neon trang trí 120k', 'equipment'),
            ('Bống mắt tre giúp hồ thủy sinh thêm sinh động. Phù hợp với nhiều hồ thủy sinh.', 'fish'),
            ('Asi sz 6-7-8 thanh lý hết bầy lúa mềm', 'fish'),
            ('Cá tứ vân 20k/con', 'fish'),
            ('Bán đàn cá cầu vồng size 5', 'fish'),
            ('Tìm mua neon vua', 'fish'),
            ('Bể cá đĩa', 'fish'),
        ]
        for text, expected in cases:
            self.assertEqual(classify({'text':text})['categories'],[expected],text)
        self.assertEqual(offer_category({'Dòng':'Cầu vồng','Dòng ghi giá':'Lũa nguyên khối cầu vồng 700k'}),'materials')

    def test_fish_feed_separates_mixed_listing(self):
        with TemporaryDirectory() as tmp,patch('aquaintel.ui.BASE',Path(tmp)/'ui'):
            rows=classify_rows([
                dict(id='1',text='Chuyển nhà cần bán\nHồ 7-3-4 + layout và ráy 800k\nBơi trong hồ 6 neon vua và 1 bút chì 200k'),
                dict(id='2',text='Chuyển nhà cần bán 6 neon vua 200k'),
                dict(id='3',text='Lũa kim sa tùng nguyên khối cầu vồng hợp bể 1m6'),
            ])
            self.assertIn('tanks',rows[0]['market_categories'])
            self.assertIn('mixed',rows[0]['market_categories'])
            self.assertIn('fish',rows[0]['classification']['categories'])
            self.assertEqual([r['id'] for r in rows if 'fish' in r['market_categories']],['2'])
            self.assertEqual(rows[2]['market_categories'],['materials'])

    def assertGoods(self, cases):
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(set(classify({'text': text})['categories']), set(expected.split()))

    def test_a_mentioned_tank_is_not_a_tank_for_sale(self):
        # Shortened from real posts that used to land in the tank tab.
        self.assertGoods([
            ('Dư đèn ufo zetlight max như hình cần bay 96W luôn chân inox', 'equipment'),
            ('- Đèn ufo zetlight f8 max. Chân A, thanh nối dài chân, chắn sáng', 'equipment'),
            ('Chân treo đèn inox - loại đẹp nâng hạ treo cao 2m thanh ngang 60cm', 'equipment'),
            ('Đường chiến lược Đèn week aqua V450 kèm chân nhôm treo 630k', 'equipment'),
            ('Tìm lọc đầu tàu cho hồ 644 ai có mik ib', 'equipment'),
            ('Tìm mua nắp đậy hồ cá 1m x 40 TPHCM', 'equipment'),
            ('cần tìm bom atman hồ 533 hàng tly', 'equipment'),
            ('Lũa kim sa tùng nguyên khối hợp bể 1m2', 'materials'),
            ('Mô hình tàu đắm trang trí hồ cá', 'materials'),
            ('Methylene Blue Sát Khuẩn Hồ Cá – Diệt Nấm', 'consumables'),
            ('ỐC NERITA RUỘT VÀNG là điểm nhấn tuyệt đẹp cho mọi hồ thủy sinh', 'invertebrates'),
            ('Chốt Cá lau kiếng về dọn bể cá a/e ơi', 'fish'),
            ('Dứa thuỷ sinh. Bổ sung Tết cho hồ đẹp xinh các bác ơi', 'plants'),
            # Sizes alone fit driftwood and stones as well as tanks.
            ('Cao 50 ngan 50 sâu 25 e vừa bán vừa tặng giá 450k', 'unknown'),
            ('Lắp đặt tại Hồ Chí Minh', 'unknown'),
        ])

    def test_tanks_for_sale_in_sellers_shorthand(self):
        self.assertGoods([
            ('Tìm hồ 50cm bả keo', 'tanks'),
            ('Kiếm hồ 633 để pass hồ 433 + chân hồ 431', 'tanks'),
            ('Thanh lý hồ ko .1205060 giá 650k', 'tanks'),
            ('1606080 12 li . Giá 2tr5', 'tanks'),
            ('60,40,40 - 80,40,40 1 mặt siêu trong 8li mvt giấu keo', 'tanks'),
            ('Cần tly bộ 844 kV bình Tân', 'tanks'),
            ('844 8li lọc bơm 400k', 'tanks equipment'),
            ('Chân kệ hồ cá em nhận làm theo mọi mẫu', 'tanks'),
            ('Chân sắt 1: 120x50x63 450k', 'tanks'),
            ('Pass bể cá dĩa 1m2', 'tanks'),
            ('Thanh lý bộ hồ 3 cái luôn máy bơm lọc. Không đèn. Kích thước 1mx50x50', 'tanks equipment'),
        ])

    def test_accents_tell_homonyms_apart(self):
        self.assertGoods([
            ('Mẫu nào cũng đẹp mời anh em lựa', 'unknown'),
            ('Món này tự vận chuyển nha', 'unknown'),
            ('Q6 Bình Tiên, bấm vào ảnh xem thông tin', 'unknown'),
            ('Cám ơn quý khách đã ủng hộ shop', 'unknown'),
            ('Cả bộ lúa bèo', 'unknown'),
            ('Saigon. Tân Bình. Bàu Cát', 'unknown'),
            ('I am Optimus Prime', 'unknown'),
            ('Có 2 bé bụng lửa mái ở Hà Nội', 'fish'),
            ('củ sừng size 40cm:800 K hồng Vĩ size 37cm 400 K', 'fish'),
            ('Em còn 15kg sạn như hình', 'materials'),
            ('cần trừ đèn 2 hàng bóng Aqua M10, thích hợp cho bối, huyết, két', 'equipment'),
            ('Đèn lon 100W - Tăng màu cá vàng cá chép', 'equipment'),
            ('1 Bụi Helena Gân Bò', 'plants'),
            ('Tôi có l.ọ.c thùng cần bay', 'equipment'),
        ])

    def test_combo_keeps_every_product(self):
        self.assertGoods([
            ('PASS TRỌN BỘ HỒ CÁ LA HÁN (HỒ + LỌC + ĐÈN + CÁ)', 'tanks equipment fish'),
            ('Hồ 533 8 li + Lọc XBL 300 + đèn S3 plus Giá 300k', 'tanks equipment'),
            ('hồ cub50 150\n2 em tambra size 8 9 300', 'tanks fish'),
        ])
