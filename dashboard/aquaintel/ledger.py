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


def ledger(path: Path, request: dict) -> list[dict]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute('''CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT, kind TEXT, category TEXT,
            name TEXT, milli INTEGER, unit TEXT, price INTEGER, total INTEGER,
            note TEXT, revision INTEGER DEFAULT 1, removed INTEGER DEFAULT 0)''')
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
        return [dict(row) for row in db.execute('SELECT * FROM entries WHERE removed=0 ORDER BY day DESC,id DESC')]
