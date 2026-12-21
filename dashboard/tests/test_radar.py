import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from aquaintel.radar import DEFAULT, classify, lead, radar, scan_youtube


class RadarTest(unittest.TestCase):
    def test_intent_and_context(self):
        self.assertEqual(classify('Cần mua 10 con Fila size 4', DEFAULT)['score'], 95)
        self.assertFalse(classify('Cần bán cá Congo 80k', DEFAULT))
        self.assertFalse(classify('Cá Congo đẹp quá', DEFAULT))
        self.assertFalse(classify('Mình đã mua cá Congo', DEFAULT))
        row = classify('Xin giá shop', DEFAULT, 'Cá Congo trưởng thành')
        self.assertTrue(row['inferred'])
        self.assertEqual(row['product'], 'Cá Congo')
        self.assertIsNone(classify('Xin giá shop', DEFAULT, 'Cá Congo và Fila'))
        self.assertIsNone(classify('Xin giá máy lọc', DEFAULT, 'Cá Congo'))
        self.assertEqual(classify('Hồ mới setup, nên thả cá gì?', DEFAULT)['intent'], 'Cần tư vấn chọn cá')

    def test_url_and_privacy(self):
        for url in ('javascript:alert(1)', 'https://www.facebook.com/x', 'https://user:pass@abc.com'):
            with self.assertRaises(ValueError):
                lead(url, 'cần mua Fila', DEFAULT)
        row = lead('https://www.tiktok.com/@example/video/123','cần mua Fila 0901234567 a@example.com',DEFAULT)
        self.assertEqual(row['source'],'TikTok')
        self.assertNotIn('0901234567',row['text'])
        self.assertNotIn('a@example.com',row['text'])

    def test_persistence_dedup_workflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'radar.sqlite'
            body=dict(action='add',url='https://example.org/thread/1',text='Cần mua Congo')
            row=radar(path,body)['rows'][0]
            self.assertEqual(row['status'],'new')
            radar(path,dict(action='update',id=row['id'],status='contacted',note='Đã hỏi size'))
            second=radar(path,body)['rows']
            self.assertEqual(len(second),1)
            self.assertEqual(second[0]['status'],'contacted')
            self.assertEqual(second[0]['note'],'Đã hỏi size')
            self.assertEqual(radar(path,dict(action='delete',id=row['id']))['rows'],[])

    def test_youtube_mock(self):
        calls=[]
        def fetch(resource,params,key):
            calls.append((resource,params))
            if resource=='search':
                return {'items':[{'id':{'videoId':'abcdefghijk'},'snippet':{'title':'Cá Congo'}}]}
            return {'items':[{'snippet':{'topLevelComment':{'id':'comment1','snippet':{'textDisplay':'Xin giá shop','publishedAt':'2026-12-01T00:00:00Z'}}}},
                             {'snippet':{'topLevelComment':{'id':'comment2','snippet':{'textDisplay':'Đẹp quá'}}}},
                             {'snippet':{'topLevelComment':{'id':'comment3','snippet':{'textDisplay':' '}}}}]}
        rows,stats=scan_youtube(DEFAULT,'fake',fetch)
        self.assertEqual(stats['videos'],1)
        self.assertEqual(stats['comments'],3)
        self.assertEqual(stats['matched'],1)
        self.assertIn('lc=comment1',rows[0]['url'])
        self.assertTrue(rows[0]['automated'])
        self.assertEqual(len(calls),4)

    def test_scan_missing_key(self):
        with self.assertRaises(ValueError):
            scan_youtube(DEFAULT,'')

    def test_google_alerts_atom(self):
        from aquaintel.radar import scan_alerts, request_alerts
        xml=b'''<feed xmlns="http://www.w3.org/2005/Atom">
          <entry><title>Can mua Fila</title><link href="https://www.google.com/url?url=https%3A%2F%2Fexample.org%2Ftopic"/><content>Can mua 5 con</content></entry>
          <entry><title>Can mua Congo</title><link href="https://www.facebook.com/post"/></entry>
          <entry><title>Ban Congo</title><link href="https://example.org/sale"/></entry></feed>'''
        rows,stats=scan_alerts(DEFAULT,'fixture',lambda _:xml)
        self.assertEqual(stats['entries'],3)
        self.assertEqual(stats['matched'],1)
        self.assertEqual(rows[0]['url'],'https://example.org/topic')
        self.assertEqual(rows[0]['via'],'Google Alerts')
        with self.assertRaises(ValueError):
            request_alerts('http://127.0.0.1:8766/')
