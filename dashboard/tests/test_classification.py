from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from aquaintel.classification import classify, ClassificationStore, offer_category
from aquaintel.ui import classify_rows

class ClassificationTest(TestCase):
    def test_examples(self):
        for text,cat in [
            ('Cao 50 ngan 50 sâu 25 e vừa bán vừa tặng giá 450k','tanks'),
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
