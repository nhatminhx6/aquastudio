"""Local cash transactions. Unit quantities in thousandths, money in whole VND."""
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import re
import sqlite3


def validate(item: dict) -> tuple:
    if not all(isinstance(item.get(k),str) for k in ('name','unit','note','day')):
        raise ValueError('Thiếu thông tin giao dịch.')
    day = date.fromisoformat(item['day'])
    today = datetime.now(timezone(timedelta(hours=7))).date()
    if day > today:
        raise ValueError('Chỉ ghi khoản đã thu hoặc chi.')
    kind, category = item['kind'], item['category']
    if kind not in ('in', 'out', 'fee') or category not in ('Cá', 'Phụ kiện', 'Thức ăn'):
        raise ValueError('Kiểm tra loại giao dịch và nhóm hàng.')
    name, unit, note = (item[key].strip() for key in ('name', 'unit', 'note'))
    if not name or not unit or len(name)>100 or len(unit)>16 or len(note)>300:
        raise ValueError('Kiểm tra tên hàng, đơn vị và ghi chú.')
    qty = str(item['qty']).replace(',', '.')
    price = item['price']
    if not re.fullmatch(r'[0-9]{1,6}(?:\.[0-9]{1,3})?', qty) or type(price) is not int:
        raise ValueError('Số lượng tối đa 3 chữ số thập phân. Đơn giá tính bằng đồng.')
    milli = int(Decimal(qty)*1000)
    total, remainder = divmod(milli*price, 1000)
    if price <= 0 or not 0 < total <= 10**12 or remainder:
        raise ValueError('Thành tiền phải là số đồng nguyên từ 1 đến 1.000 tỷ.')
    return day.isoformat(), kind, category, name, milli, unit, price, total, note


def book(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    with db:
        db.execute('''CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT, kind TEXT, category TEXT,
            name TEXT, milli INTEGER, unit TEXT, price INTEGER, total INTEGER,
            note TEXT, revision INTEGER DEFAULT 1, removed INTEGER DEFAULT 0)''')
        if db.execute('PRAGMA user_version').fetchone()[0] < 1:
            # Prices were typed in thousands ("30" for 30k) while the app still read them as đồng.
            db.execute('UPDATE entries SET price=price*1000,total=total*1000 WHERE price<1000')
            db.execute('PRAGMA user_version=1')
    return db


def ledger(path: Path, request: dict) -> list[dict]:
    with closing(book(path)) as db, db:
        action = request.get('action')
        if action == 'create':
            db.execute('INSERT INTO entries(day,kind,category,name,milli,unit,price,total,note) VALUES(?,?,?,?,?,?,?,?,?)',
                       validate(request))
        elif action in ('update','remove'):
            args = (request['id'], request['revision'])
            where = ' WHERE id=? AND revision=? AND removed=0'
            if action == 'update':
                change = db.execute('UPDATE entries SET day=?,kind=?,category=?,name=?,milli=?,unit=?,price=?,total=?,note=?,revision=revision+1'+where,
                                    validate(request)+args)
            else:
                change = db.execute('UPDATE entries SET removed=1,revision=revision+1'+where,args)
            if not change.rowcount:
                raise ValueError('Giao dịch đã thay đổi. Vui lòng tải lại sổ.')
        elif action != 'list':
            raise ValueError('Thao tác không hợp lệ.')
        return [dict(row) for row in db.execute('''SELECT * FROM entries WHERE removed=0 AND kind IN ('in','out','fee')
                                                 ORDER BY day DESC,id DESC''')]
