"""Fish stock worked out from the cashbook. Every purchase is a lot, every sale takes the oldest lot first.

Two more kinds of row live beside the cash rows: 'loss' (dead fish) and 'have' (fish owned before the app).
Neither moves money, so their total is 0. They reuse the cashbook columns and sync like any other entry.
"""
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
import re
import unicodedata

from .ledger import book

MARK = re.compile(r'\[lô ([0-9a-f]{32})\] ?')


def product(name: str, unit: str) -> tuple:
    words = ' '.join(unicodedata.normalize('NFC', name).casefold().split())
    unit = unicodedata.normalize('NFC', unit).casefold().strip()
    return words.removeprefix('cá ') or words, 'con' if unit == 'cặp' else unit


def amount(row: dict) -> int:
    pair = unicodedata.normalize('NFC', row['unit']).casefold().strip() == 'cặp'
    return row['milli']*(2 if pair else 1)


def summary(rows: list[dict]) -> dict:
    # Ids differ between synced Macs, uids do not.
    rows = sorted(rows, key=lambda r: (r['day'], r['uid']))
    lots, products = {}, {}
    for row in rows:
        if row['kind'] not in ('out', 'have'):
            continue
        key = product(row['name'], row['unit'])
        cost = row['total'] if row['kind'] == 'out' else Fraction(row['milli']*row['price'], 1000)
        lot = dict(id=row['id'], uid=row['uid'], revision=row['revision'], day=row['day'], kind=row['kind'],
                   note=row['note'], qty=amount(row), cost=cost, lost=0, sold=0, losses=[])
        lots[row['uid']] = lot
        # Later purchases win, so the name follows the latest spelling.
        products.setdefault(key, dict(unit=key[1], lots=[], short=0, results=[])).update(name=row['name'])
        products[key]['lots'].append(lot)
    for row in rows:
        found = MARK.match(row['note']) if row['kind'] == 'loss' else None
        lot = lots.get(found[1]) if found else None
        if lot:
            lot['lost'] = min(lot['qty'], lot['lost']+row['milli'])
            lot['losses'].append(dict(id=row['id'], revision=row['revision'], day=row['day'], qty=row['milli'],
                                      note=row['note'][found.end():]))
    unmatched = []
    for row in rows:
        if row['kind'] != 'in':
            continue
        item = products.get(product(row['name'], row['unit']))
        qty = need = amount(row)
        cost = Fraction(0)
        for lot in item['lots'] if item else ():
            alive = lot['qty']-lot['lost']
            take = min(need, alive-lot['sold']) if lot['day'] <= row['day'] else 0
            if take > 0:
                lot['sold'] += take
                need -= take
                cost += Fraction(lot['cost']*take, alive)
        if need:
            unmatched.append(dict(id=row['id'], revision=row['revision'], day=row['day'], name=row['name'],
                                  unit=product(row['name'], row['unit'])[1], qty=qty, missing=need,
                                  total=round(Fraction(row['total']*need, qty)), known=bool(item)))
            if item:
                item['short'] += need
        if need < qty:
            item['results'].append(dict(day=row['day'], qty=qty-need, revenue=round(Fraction(row['total']*(qty-need), qty)),
                                        cost=round(cost)))
    for item in products.values():
        for lot in item['lots']:
            alive = lot['qty']-lot['lost']
            lot['left'] = alive-lot['sold']
            lot['value'] = round(Fraction(lot['cost']*lot['left'], alive)) if alive else 0
            # Survivors carry the cost of the dead. With no survivors the whole lot is a loss.
            lot['each'] = round(Fraction(lot['cost']*1000, alive)) if alive else None
            if not alive:
                item['results'].append(dict(day=max(x['day'] for x in lot['losses']), qty=0, revenue=0, cost=round(lot['cost'])))
            lot['cost'] = round(lot['cost'])
        for field in ('qty', 'lost', 'sold', 'left', 'value'):
            item[field] = sum(lot[field] for lot in item['lots'])
        item['lots'].reverse()
    return dict(products=sorted(products.values(), key=lambda p: (-p['value'], -p['left'], p['name'])),
                unmatched=unmatched[::-1],
                fees=[dict(day=r['day'], total=r['total']) for r in rows if r['kind'] == 'fee'])


def number(value) -> int:
    text = str(value).strip().replace(',', '.')
    if not re.fullmatch(r'[0-9]{1,6}(?:\.[0-9]{1,3})?', text) or not Decimal(text):
        raise ValueError('Nhập số lượng lớn hơn 0.')
    return int(Decimal(text)*1000)


def past(value: str) -> str:
    try:
        day = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError('Chọn ngày.') from None
    if day > datetime.now(timezone(timedelta(hours=7))).date():
        raise ValueError('Không ghi ngày trong tương lai.')
    return day.isoformat()


def written(value, limit: int) -> str:
    if not isinstance(value, str) or len(value.strip()) > limit:
        raise ValueError(f'Tối đa {limit} ký tự.')
    return value.strip()


def read(db) -> dict:
    db.execute('''INSERT INTO sync_ids SELECT id,lower(hex(randomblob(16))) FROM entries
                  WHERE id NOT IN (SELECT id FROM sync_ids)''')
    return summary([dict(r) for r in db.execute(
        "SELECT entries.*,uid FROM entries JOIN sync_ids USING(id) WHERE removed=0 AND category='Cá'")])


def insert(db, day, kind, name, milli, unit, price, note):
    db.execute('''INSERT INTO entries(day,kind,category,name,milli,unit,price,total,note)
                  VALUES(?,?,'Cá',?,?,?,?,0,?)''', (day, kind, name, milli, unit, price, note))


def stock(path: Path, request: dict) -> dict:
    with closing(book(path)) as db, db:
        # The same table sync.py uses, so a lot keeps one name on every Mac.
        db.execute('CREATE TABLE IF NOT EXISTS sync_ids (id INTEGER PRIMARY KEY, uid TEXT UNIQUE)')
        db.execute('BEGIN IMMEDIATE')
        now = read(db)
        action = request.get('action')
        if action == 'list':
            return now
        if action == 'loss':
            item, lot = next(((p, x) for p in now['products'] for x in p['lots'] if x['uid'] == request['lot']), (None, None))
            if not lot:
                raise ValueError('Lô này không còn trong kho. Tải lại trang.')
            day, milli = past(request['day']), number(request['qty'])
            if day < lot['day']:
                raise ValueError('Ngày hao hụt không thể trước ngày nhập lô.')
            if milli > min(lot['qty']-lot['lost'], item['left']):
                raise ValueError(f"Chỉ còn {min(lot['qty']-lot['lost'], item['left'])/1000:g} {item['unit']} để ghi hao hụt.")
            insert(db, day, 'loss', item['name'], milli, item['unit'], 0, f"[lô {lot['uid']}] {written(request.get('note', ''), 200)}".strip())
        elif action == 'have':
            name, unit, price = written(request['name'], 100), written(request['unit'], 16), request['price']
            if not name or not unit:
                raise ValueError('Nhập tên cá và đơn vị.')
            if type(price) is not int or not 0 <= price <= 10**9:
                raise ValueError('Kiểm tra giá vốn.')
            insert(db, past(request['day']), 'have', name, number(request['qty']), unit, price, written(request.get('note', ''), 300))
        elif action == 'remove':
            change = db.execute("""UPDATE entries SET removed=1,revision=revision+1
                                   WHERE id=? AND revision=? AND removed=0 AND kind IN ('loss','have')""",
                                (request['id'], request['revision']))
            if not change.rowcount:
                raise ValueError('Mục này đã thay đổi. Tải lại trang.')
        elif action == 'assign':
            # Name the sale after the stock it came from and keep the wording typed at the time in its note.
            name = next((p['name'] for p in now['products'] if p['name'] == request['name']), None)
            sale = next((s for s in now['unmatched'] if (s['id'], s['revision']) == (request['id'], request['revision'])), None)
            if not name or not sale:
                raise ValueError('Đơn bán đã thay đổi. Tải lại trang.')
            db.execute("""UPDATE entries SET name=?,revision=revision+1,
                          note=substr(CASE WHEN note='' THEN name ELSE name||' · '||note END,1,300) WHERE id=?""", (name, sale['id']))
        else:
            raise ValueError('Thao tác không hợp lệ.')
        return read(db)
