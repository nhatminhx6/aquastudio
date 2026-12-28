"""Where a post says it is: "Tỉnh" or "Tỉnh/Quận", read only from words in the text.

Names follow the way sellers still write them, before the 2025 mergers. Accents, when written, must be those of the
place, so "đi ăn" is not Dĩ An and "giá lại" is not Gia Lai. Anything unclear is left out, never guessed.
"""
import re
import unicodedata

from .prices import fold

HCM = 'TP.HCM'
# One line per area: name, then other ways to write it and well-known spots inside it.
AREAS = {
    HCM: '''= sài gòn, saigon, sg, hcm, tphcm, tp hcm, tpchm, hồ chí minh
        Gò Vấp = gvap, ngã 5 chuồng chó
        Thủ Đức = tduc, thử đức, linh trung, linh xuân, linh chiểu, hiệp bình, tam bình, trường thọ, gigamall
        Bình Thạnh = bthanh, hàng xanh, quang bình thạnh, ninh bình thạnh
        Tân Bình = tbinh, bảy hiền
        Tân Phú = tphu, qtân phú, phú thọ hòa, tây thạnh, tân sơn nhì
        Bình Tân = btan, an lạc, bình trị đông, bình hưng hòa, tên lửa
        Phú Nhuận
        Bình Chánh = vĩnh lộc a, vĩnh lộc b, vĩnh lộc
        Hóc Môn = hmon, bà điểm, xuân thới, an sương
        Nhà Bè
        Củ Chi = cũ chi
        Cần Giờ
        Quận 12 = an phú đông, thạnh lộc, thới an, trung mỹ tây, ngã tư ga
        Quận 2 = thảo điền, cát lái
        Quận 9 = phước long b, vinhomes grand park, long trường
        Quận 11 = đầm sen, lạc long quân q11
        Quận 7 = phú mỹ hưng''',
    'Bình Dương': '''
        Dĩ An = dỉ an, chiêu liêu
        Thuận An = lái thiêu
        Thủ Dầu Một = tdm
        Tân Uyên
        Bến Cát = mỹ phước
        = vsip, thành phố mới bình dương''',
    'Đồng Nai': '''
        Biên Hòa = hố nai, trảng dài
        Long Thành
        Nhơn Trạch
        Trảng Bom
        Long Khánh''',
    'Long An': '''
        Đức Hòa
        Bến Lức
        Cần Giuộc
        Cần Đước
        Tân An''',
    'Hà Nội': '''= hn, hanoi
        Hà Đông = xa la
        Cầu Giấy
        Long Biên
        Hoàng Mai = linh đàm
        Thanh Xuân
        Đống Đa
        Ba Đình
        Hoàn Kiếm
        Hai Bà Trưng = bạch mai
        Tây Hồ
        Từ Liêm = bắc từ liêm, nam từ liêm, phùng khoang, cầu diễn
        Hoài Đức = trạm trôi
        Đan Phượng
        Thanh Trì
        Gia Lâm
        Đông Anh
        Sóc Sơn
        Thạch Thất
        Sơn Tây''',
    'Vũng Tàu': '= bà rịa, brvt',
    'Khánh Hòa': '= nha trang, cam ranh',
    'Lâm Đồng': '= đà lạt, bảo lộc',
    'Tiền Giang': '= mỹ tho',
    'Bình Thuận': '= phan thiết',
    'Bình Định': '= quy nhơn',
    'Bình Phước': '= đồng xoài, chơn thành',
    'Đắk Lắk': '= đăk lăk, đaklak, daklak, buôn ma thuột, bmt',
    'Đắk Nông': '= đăk nông',
    'Gia Lai': '= pleiku',
    'Kiên Giang': '= rạch giá, phú quốc',
    'An Giang': '= long xuyên, châu đốc',
    'Quảng Nam': '= hội an, tam kỳ',
    'Quảng Ninh': '= hạ long',
    'Nghệ An': '= tp vinh, thành phố vinh',
    'Hà Nam': '= phủ lý',
    'Phú Thọ': '= việt trì',
    **dict.fromkeys(('Tây Ninh', 'Cần Thơ', 'Đà Nẵng', 'Huế', 'Hải Phòng', 'Hải Dương', 'Nam Định', 'Bắc Giang', 'Hưng Yên', 'Thái Bình',
                     'Thái Nguyên', 'Vĩnh Phúc', 'Hòa Bình', 'Ninh Bình', 'Thanh Hóa', 'Hà Tĩnh', 'Quảng Bình', 'Quảng Trị', 'Quảng Ngãi', 'Phú Yên',
                     'Ninh Thuận', 'Kon Tum', 'Bến Tre', 'Trà Vinh', 'Vĩnh Long', 'Đồng Tháp', 'Hậu Giang', 'Sóc Trăng', 'Bạc Liêu', 'Cà Mau', 'Lào Cai',
                     'Yên Bái', 'Lạng Sơn', 'Cao Bằng', 'Sơn La', 'Lai Châu', 'Điện Biên', 'Tuyên Quang', 'Hà Giang', 'Bắc Kạn'), ''),
    'Bắc Ninh': '= vsip-bắc ninh, vsip bắc ninh',
}
# Streets, dishes and plain words that contain a place name.
NOT_PLACES = 'xa lộ hà nội, điện biên phủ, bún bò huế, thái bình dương, long an toàn, long an tâm, tân sơn nhất, quảng ninh reef, đất nung bình định'
# Also ordinary words: the first group counts without accents only after "ở", "kv"…, the second always needs that.
LOOSE = {'di an', 'gia lai', 'son la', 'ha nam', 'hue', 'lai chau', 'hoi an', 'ha long', 'xa la', 'thoi an', 'an lac', 'ba ria', 'hoang mai'}
WORDY = {'can gio', 'dong anh', 'cao bang', 'hoa binh', 'thai binh', 'son tay', 'long truong', 'ten lua', 'bach mai', 'tan an', 'my phuoc', 'vinh loc',
         'quang binh', 'ninh binh', 'long thanh', 'tdm', 'phu quoc'}
CUE = re.compile(r'(?:(?<!\w)(?:o|tai|kv|khu vuc|tp|thanh pho|tinh|q|quan|h|huyen|tx|xa|phuong|p|gan|dc|dia chi|tu)|[-,:(/|])\s*[.:]?\s*$')
SENT = re.compile(r'(?<!\w)(?:s.?h.?i.?p|gui|giao|chuyen)(?: hang)? (?:di|ra|vao|ve|toi|xuong)\s*$')
WARD = r'(?<!\[#)(?P<q>q|quan)\s?\.?\s?(?P<n>1[0-2]|[1-9])(?![.,/]\d{3})'


def table():
    names = {}
    for province, lines in AREAS.items():
        names[province] = province
        for line in lines.split('\n'):
            name, _, others = (part.strip() for part in line.partition('='))
            area = f'{province}/{name}' if name else province
            for word in filter(None, [name, *(o.strip() for o in others.split(','))]):
                names.setdefault(word, area)
    names.pop(HCM)
    names['tp.hcm'] = HCM
    names.update(dict.fromkeys(NOT_PLACES.split(', ')))
    found = {}
    for word, area in names.items():
        found.setdefault(fold(word), []).append((word.lower(), area))
    return found


def marks(word):
    return {c for c in unicodedata.normalize('NFD', word.replace('đ', 'd\u0335')) if ord(c) > 127}


def written(shown, name):
    """No accent that the name does not have. "Q.Gò vap" and "Biên Hoà" pass, "đi ăn" does not."""
    words = shown.split(), name.split()
    return len(words[0]) == len(words[1]) and all(marks(a) <= marks(b) for a, b in zip(*words))


NAMES = table()
RULE = re.compile(r'(?<!\w)(?:'+WARD+'|(?P<name>'+'|'.join(re.escape(n) for n in sorted(NAMES, key=len, reverse=True))+r'))(?!\w)')
# Also wards of Dĩ An, Tân Uyên or Biên Hòa.
SHARED = {HCM+'/Tân Bình', HCM+'/Tân Phú'}


def areas(shown, plain):
    """Areas in the order written. shown and plain are one text with and without accents, position for position."""
    found = []
    for m in RULE.finditer(plain):
        if m['q']:
            if marks(shown[m.start('q'):m.end('q')]) <= marks('quận'):
                found.append((m.start(), m.end(), f"{HCM}/Quận {m['n']}"))
            continue
        said, key = shown[m.start():m.end()], m['name']
        area = next((a for name, a in NAMES[key] if written(said, name)), None)
        if not area or SENT.search(plain[:m.start()]):
            continue
        if (key in WORDY or key in LOOSE and not marks(said)) and not CUE.search(plain[:m.start()]):
            continue
        found.append((m.start(), m.end(), area))
    if not any(a.startswith(HCM) and a not in SHARED for _, _, a in found):
        found = [f for i, f in enumerate(found) if not (f[2] in SHARED and i+1 < len(found) and found[i+1][0]-f[1] <= 25
                                                      and found[i+1][2].split('/')[0] in ('Bình Dương', 'Đồng Nai'))]
    listed = list(dict.fromkeys(a for *_, a in found))
    # "Q12 HCM" is one place.
    return [a for a in listed if not any(b.startswith(a+'/') for b in listed)]


def label(area):
    """Districts of the two big cities are known by name alone."""
    province, _, district = area.partition('/')
    return district if district and province in (HCM, 'Hà Nội') else f'{district}, {province}' if district else province
