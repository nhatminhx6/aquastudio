from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from aquaintel.demand import ASK, BUY, SELL, TAKE, catalog, report, signals
from aquaintel.native import EmbeddedJob


def post(pid, text, comments=(), date=None):
    return dict(id=str(pid), url='https://www.facebook.com/groups/demo/posts/'+str(pid)+'/',
                text=text, comments=[dict(text=c) for c in comments],published_at=date)


class DemandTests(TestCase):
    def test_quotes_and_intent(self):
        r=post(1,'Cần mua 10 con HONG MI BONG DEM size 5-6 giá 200k')
        event,=signals(r,catalog('Hồng mi bóng đêm|HMBD'))
        self.assertEqual((event['kind'],event['qty'],event['size'],event['price']),(BUY,'10 con','5-6','200k'))
        self.assertEqual(signals(post(2,'Tìm HMBD'),catalog('Hồng mi bóng đêm|HMBD'))[0]['name'],'Hồng mi bóng đêm')

    def test_plus_and_minus(self):
        names=catalog('Fila')
        for text,kind in (('E cần - 2 em fila sz 12',SELL),('Cần (-) fila 200k',SELL),('Cần + fila sz 8',BUY),('E cần (+) 2 fila',BUY)):
            self.assertEqual([s['kind'] for s in signals(post(1,text),names)],[kind],text)

    def test_context(self):
        names=catalog('Congo,Fila')
        row=post(1,'Congo 200k',['Xin giá','Chốt 5 con','Cá đẹp quá','Đã chốt','Tìm Kris'])
        self.assertEqual([s['kind'] for s in signals(row,names)],[SELL,ASK,TAKE])
        self.assertEqual(signals(post(2,'Congo và Fila',['Xin giá']),names),[])
        self.assertEqual(signals(post(3,'Bán đèn Congo 500k'),names),[])
        self.assertEqual(signals(post(4,'Tìm Congo và Fila size 5 200k'),names)[0]['price'],None)

    def test_snapshot_dedup_and_missing_dates(self):
        r=post(1,'Tìm Congo',['Xin giá'])
        data=report([r,r],'Congo',0)
        self.assertEqual((data['posts'],data['missing'],data['rows'][0]['buy']),(1,2,1))
        self.assertEqual(report([r],'Congo',7)['rows'][0]['events'],[])

    def test_window(self):
        data=report([post(1,'Tìm Congo',date='2026-12-11T18:00:00Z'),
                     post(2,'Mình cần mua Congo',date='2026-12-11T10:00:00Z')],
                    'Congo',7,date(2026,12,18))
        self.assertEqual(data['rows'][0]['buy'],1)
        self.assertEqual(data['rows'][0]['previous'],1)

    def test_collect(self):
        with TemporaryDirectory() as root:
            job=EmbeddedJob(Path(root)/'ui')
            opts=dict(url='https://www.facebook.com/groups/demo/',limit=1,comments=True,
                      survey='demand',keywords='Congo',priceOnly=True)
            job.start(opts)
            job.batch(dict(token=job.poll()['token'],rows=[post(1,'Đèn 200k'),post(2,'Cần mua Congo')]))
            self.assertEqual(job.state()['rejected'],1)
            self.assertEqual(job.rows()[0]['intent'],BUY)
            self.assertFalse(job.rows()[0].get('offers'))
            job.start(dict(opts,survey='discover',keywords=''))
            job.batch(dict(token=job.poll()['token'],rows=[post(3,'Tìm Fila size 7')]))
            self.assertEqual(job.rows()[0]['candidate'],'Fila')
            self.assertEqual(job.rows()[0]['signals'],[])

    def test_auto_from_price_evidence(self):
        sale=post(1,'Congo size 6 120k')
        sale['offers']=[{'Dòng':'Congo'},{'Dòng':'Congo trống'}]
        result=report([sale,post(2,'Cần tìm Congo trống'),post(3,'Cần tìm tên khai sinh cho em'),
                       post(4,'Cá hiền'),post(5,'Lẩu cá THANH ĐA')],'',0)
        self.assertEqual(result['ideas'],[])
        fish,=result['rows']
        self.assertEqual((fish['name'],fish['buy'],fish['supply']),('Congo',1,1))
        self.assertEqual(result['dated'],0)

    def test_collect_without_keywords(self):
        with TemporaryDirectory() as root:
            job=EmbeddedJob(Path(root)/'ui')
            job.start(dict(url='https://www.facebook.com/groups/demo/',limit=2,comments=True,
                           survey='demand',keywords=''))
            job.batch(dict(token=job.poll()['token'],rows=[
                post(1,'Cần mua 10 con Fila size 5'),
                post(2,'Congo 120k',['Xin giá']),
            ]))
            rows=job.rows()
            self.assertEqual(len(rows),2)
            self.assertEqual(rows[0]['signals'][0]['name'],'Fila')
            self.assertEqual(rows[0]['intent'],BUY)
            self.assertEqual([s['kind'] for s in rows[1]['signals']],[SELL,ASK])
