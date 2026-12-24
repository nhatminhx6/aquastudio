from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json

from aquaintel import storage, sync
from aquaintel.ledger import ledger
from aquaintel.stock import stock


class StockTest(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root/'cashbook.sqlite'

    def cash(self, kind, name, qty, price, day, unit='con', path=None, **more):
        return ledger(path or self.path, dict(action='create', kind=kind, category='Cá', name=name, unit=unit,
                                              qty=str(qty), price=price, note='', day=day) | more)

    def do(self, action='list', path=None, **body):
        return stock(path or self.path, dict(body, action=action))

    def test_survivors_carry_the_dead(self):
        self.cash('out', 'Congo', 100, 20000, '2026-01-01')
        lot, = self.do()['products'][0]['lots']
        self.do('loss', lot=lot['uid'], qty='15', day='2026-01-02', note='sốc nước')
        self.cash('in', 'cá  congo', 17, 50000, '2026-01-03', unit='Con')
        self.cash('fee', 'Ship', 1, 30000, '2026-01-03')
        data = self.do()
        fish, = data['products']
        self.assertEqual((fish['left'], fish['lost'], fish['sold']), (68000, 15000, 17000))
        self.assertEqual(fish['lots'][0]['each'], 23529)
        self.assertEqual(fish['results'], [dict(day='2026-01-03', qty=17000, revenue=850000, cost=400000)])
        self.assertEqual(fish['value'], 1600000)
        self.assertEqual((data['unmatched'], data['fees']), ([], [dict(day='2026-01-03', total=30000)]))
        self.assertEqual(fish['lots'][0]['losses'][0]['note'], 'sốc nước')
        # Neither the cashbook nor its counter shows rows that move no money.
        self.assertEqual({r['kind'] for r in ledger(self.path, dict(action='list'))}, {'in', 'out', 'fee'})
        self.assertEqual(next(x['count'] for x in storage.extras(self.root) if x['id'] == 'cash'), 3)

    def test_oldest_lot_first_and_pairs(self):
        self.cash('out', 'Fila', 10, 10000, '2026-01-01')
        self.cash('out', 'Fila', 5, 40000, '2026-01-05', unit='cặp')
        self.cash('in', 'Fila', 12, 30000, '2026-01-06')
        fish, = self.do()['products']
        self.assertEqual([x['left'] for x in fish['lots']], [8000, 0])
        self.assertEqual(fish['results'][0]['cost'], 140000)

    def test_unmatched_sales_wait_then_join_a_lot(self):
        self.cash('out', 'Fila', 22, 84000, '2026-01-02')
        self.cash('in', 'Fila', 1, 90000, '2026-01-01')
        self.cash('in', 'Fila mái', 30, 100000, '2026-01-03')
        data = self.do()
        self.assertEqual([(s['name'], s['missing'], s['known']) for s in data['unmatched']],
                         [('Fila mái', 30000, False), ('Fila', 1000, True)])
        sale = data['unmatched'][0]
        data = self.do('assign', id=sale['id'], revision=sale['revision'], name='Fila')
        fish, = data['products']
        self.assertEqual((fish['left'], fish['short']), (0, 9000))
        self.assertEqual(data['unmatched'][0]['total'], 800000)
        self.assertEqual(fish['results'][0]['revenue'], 2200000)
        row = next(r for r in ledger(self.path, dict(action='list')) if r['id'] == sale['id'])
        self.assertEqual((row['name'], row['note'], row['total']), ('Fila', 'Fila mái', 3000000))
        with self.assertRaises(ValueError):
            self.do('assign', id=sale['id'], revision=sale['revision'], name='Fila')

    def test_owned_fish_and_total_loss(self):
        data = self.do('have', name='Mị nương', unit='con', qty='4', price=50000, day='2026-01-01', note='')
        lot, = data['products'][0]['lots']
        with self.assertRaises(ValueError):
            self.do('loss', lot=lot['uid'], qty='5', day='2026-01-02')
        with self.assertRaises(ValueError):
            self.do('loss', lot=lot['uid'], qty='1', day='2025-12-31')
        fish, = self.do('loss', lot=lot['uid'], qty='4', day='2026-01-02')['products']
        self.assertEqual((fish['left'], fish['value'], fish['lots'][0]['each']), (0, 0, None))
        self.assertEqual(fish['results'], [dict(day='2026-01-02', qty=0, revenue=0, cost=200000)])
        dead = fish['lots'][0]['losses'][0]
        fish, = self.do('remove', id=dead['id'], revision=dead['revision'])['products']
        self.assertEqual(fish['left'], 4000)
        self.assertEqual(self.do('remove', id=lot['id'], revision=lot['revision'])['products'], [])
        for bad in [dict(price=-1), dict(name=' '), dict(qty='0'), dict(day='2999-01-01'), dict(day='x')]:
            with self.assertRaises(ValueError):
                self.do('have', **dict(name='A', unit='con', qty='1', price=0, day='2026-01-01') | bad)
        bought = self.cash('out', 'Congo', 1, 1000, '2026-01-01')[0]
        with self.assertRaises(ValueError):
            self.do('remove', id=bought['id'], revision=1)

    def test_losses_follow_their_lot_to_another_mac(self):
        hub, mac = self.root/'hub'/'data', self.root/'mac'/'data'
        sync.configure(hub, dict(role='hub'))
        sync.configure(mac, dict(role='client', host='demo@mini.local', path='/x', minutes=1))
        # The hub already has a row, so the same lot gets a different id there.
        self.cash('out', 'Krisna', 1, 1000, '2026-01-01', path=hub/'cashbook.sqlite')
        self.cash('out', 'Congo', 10, 20000, '2026-01-01', path=mac/'cashbook.sqlite')
        lot = self.do(path=mac/'cashbook.sqlite')['products'][0]['lots'][0]
        self.do('loss', path=mac/'cashbook.sqlite', lot=lot['uid'], qty='3', day='2026-01-02')
        for _ in range(2):
            sync.replicate(mac, lambda r: json.loads(sync.encode(sync.exchange(hub, json.loads(sync.encode(r))))))
        for root in (hub, mac):
            found = {p['name']: p['left'] for p in self.do(path=root/'cashbook.sqlite')['products']}
            self.assertEqual(found, {'Congo': 7000, 'Krisna': 1000})
