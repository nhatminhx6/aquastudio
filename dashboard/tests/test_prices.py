from unittest import TestCase
from tempfile import TemporaryDirectory
from pathlib import Path
from aquaintel.native import EmbeddedJob
from aquaintel.prices import quotes
from aquaintel.ui import archive_rows


class Prices(TestCase):
    def test_match(self):
        row = dict(text='HONG MI BONG DEM size 5-6 250k/e, ship 30k\nCongo sz 7\nGiá 120.000đ')
        found = quotes(row,'Hồng mi bóng đêm, Congo',False)
        self.assertEqual([(r['Size'],r['Giá gốc']) for r in found],[('5-6','250k/e'),('7','120.000đ')])

    def test_skip(self):
        for text in ['Congo ship 50k','Đèn Congo 250k','Congo 1xx','Congo 220',
                     'Congo inbox\nBể 500k','Congo 20-30k','Tìm mua Congo 50k',
                     'Congo 60k Fila 100k','Congo 5cm','Congo bao nhiêu 60k?',
                     'Congo 1m2','Congo 500k 600k','Congola 60k']:
            self.assertFalse(quotes(dict(text=text),'Congo',True),text)

    def test_collect(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp)/'ui'
            job=EmbeddedJob(base)
            job.start(dict(url='https://www.facebook.com/groups/demo/',limit=1,comments=True,
                           priceOnly=True,keywords='Congo'))
            job.batch(dict(token=job.poll()['token'],rows=[dict(id='1',text='Đèn 200k')]))
            self.assertEqual(job.rows(),[])
            job.stop()
            job=EmbeddedJob(base)
            job.start({},True)
            self.assertIn('1',job.poll()['excluded'])
            job.batch(dict(token=job.poll()['token'],rows=[dict(id='2',text='Cá mới',
                       comments=[dict(text='Congo size 5 80k')])]))
            self.assertFalse(job.poll())
            row,=archive_rows(job.output)
            self.assertEqual(row['offers'][0]['Nguồn'],'Bình luận')
            self.assertIn('80k',(job.output/'posts.csv').read_text())
            self.assertFalse(quotes(row,'Congo',False))
