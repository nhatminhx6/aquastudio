from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from aquaintel import ui
from aquaintel.native import EmbeddedJob


class FishPricesInApp(TestCase):
    def test_enriched_rows_keep_every_lot_and_replace_the_scan_reading(self):
        line = 'Xả 80 bé molly một trăm ka combo 40 bé một trăm ka'
        scanned = {'Dòng': 'molly', 'Size': '—', 'Giá gốc': '1', 'Nguồn': 'Bài', 'Ghi chú': 'Tự lọc · cần kiểm tra', 'Dòng ghi giá': line}
        with TemporaryDirectory() as tmp, mock.patch.object(ui, 'BASE', Path(tmp)/'ui'):
            row, = ui.classify_rows([dict(id='1', text=line, offers=[scanned])])
        self.assertEqual([(o['Số lượng'], o['Đơn giá'], o['category']) for o in row['offers']], [(80, 1250, 'fish'), (40, 2500, 'fish')])

    def test_price_scan_keeps_posts_with_slang_prices(self):
        with TemporaryDirectory() as tmp:
            for keywords, kept in (('', ['1', '2']), ('fila', ['2'])):
                job = EmbeddedJob(Path(tmp)/('ui'+keywords))
                job.start(dict(url='https://www.facebook.com/groups/demo/', limit=9, comments=False, priceOnly=True, keywords=keywords))
                job.batch(dict(token=job.poll()['token'], rows=[dict(id='1', text='11 thần tiên (150)'), dict(id='2', text='5 fila 400/1'), dict(id='3', text='Đèn 6.0.0')]))
                self.assertEqual(sorted(r['id'] for r in job.rows()), kept)
