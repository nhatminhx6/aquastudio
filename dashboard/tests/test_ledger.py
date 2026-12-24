from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.request import Request, urlopen
from contextlib import closing
import json
import sqlite3
import threading

from aquaintel.ledger import ledger
from aquaintel.ui import Handler, ThreadingHTTPServer, HOST


class TestLedger(TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path=Path(directory.name)/'cashbook.sqlite'
        self.item=dict(action='create',kind='out',category='Cá',name='Congo',unit='con',
                       qty='10',price=80000,note='',day='2026-01-05')

    def test_persistent(self):
        row,=ledger(self.path,self.item)
        self.assertEqual(row['total'],800000)
        change=dict(self.item,action='update',revision=1,id=row['id'],qty='1,5',category='Thức ăn',unit='kg')
        edited,=ledger(self.path,change)
        self.assertEqual(edited['total'],120000)
        with self.assertRaises(ValueError):
            ledger(self.path,change)
        ledger(self.path,dict(action='remove',revision=2,id=row['id']))
        self.assertEqual(ledger(self.path,dict(action='list')),[])

    def test_old_prices_become_thousands_once(self):
        ledger(self.path,self.item)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO entries(day,kind,category,name,milli,unit,price,total,note) VALUES('2026-01-04','in','Cá','Fila',30000,'con',30,900,'')")
            db.execute('PRAGMA user_version=0')
        for _ in range(2):
            rows=ledger(self.path,dict(action='list'))
            self.assertEqual([(r['price'],r['total']) for r in rows],[(80000,800000),(30000,900000)])

    def test_validation(self):
        for invalid in [dict(day='2999-02-01'),dict(qty='-1'),dict(price=1.5),dict(qty='0.001',price=1),dict(name='  '),dict(kind='none'),dict(qty='0')]:
            with self.assertRaises(ValueError):
                ledger(self.path,self.item|invalid)

    def test_http(self):
        with patch('aquaintel.ui.BASE',self.path.parent/'ui'), ThreadingHTTPServer((HOST,0),Handler) as server:
            server.secret='fixture'
            server.job=None
            threading.Thread(target=server.serve_forever,daemon=True).start()
            base=f'http://{HOST}:{server.server_port}'
            try:
                for path,fragment in [('/','#cash'),('/workspace.css','#jobModes'),('/ledger.css','.cashgrid'),('/ledger.js','openLedger')]:
                    with urlopen(base+path) as resp:
                        self.assertIn(fragment,resp.read().decode())
                for item in [self.item,self.item|dict(kind='in',price=120000),self.item|dict(kind='fee',qty='1',price=50000)]:
                    req=Request(base+'/ledger',json.dumps(item).encode(),{'Origin':base,'Content-Type':'application/json'})
                    with urlopen(req) as resp:
                        data=json.load(resp)
                self.assertEqual(sum(r['total']*(1 if r['kind']=='in' else -1) for r in data),350000)
            finally:
                server.shutdown()
