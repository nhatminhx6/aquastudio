"""Vẽ ảnh nền hồ ảo (nước, kính, nền cát / nền đất) theo phối cảnh một hồ kính thật.
Chạy: python3 scripts/ve-nen.py cat   (hoặc dat; cần numpy, pillow). Thêm tên tệp để vẽ thử cỡ nhỏ.
Số đo camera phải khớp với src/lib/canh.ts."""
import sys
import numpy as np
from PIL import Image
from pathlib import Path
RA = Path(__file__).parent.parent / 'src/assets'
THU = sys.argv[2] if len(sys.argv) > 2 else ''
W, H, SS = (900, 600, 2) if THU else (1800, 1200, 2)
D, SAU, MAT, ASP = 2.6, .8, .55, 1.5       # xa camera, sâu hồ, cao mắt, rộng/cao
NUOC = .955                                # mực nước
rng = np.random.default_rng(7)
def tron(a, b, x): x = np.clip((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x)
def nhieu(x, y, seed, n=512):
    g = np.random.default_rng(seed).random((n, n)).astype('f4')
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int); fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b, c, d = g[yi % n, xi % n], g[yi % n, (xi + 1) % n], g[(yi + 1) % n, xi % n], g[(yi + 1) % n, (xi + 1) % n]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy
def fbm(x, y, s, o=4): return sum(nhieu(x * 2**i, y * 2**i, s + i) * .5**(i + 1) for i in range(o)) / (1 - .5**o)
def cao(x, z):
    t = np.clip(z / SAU, 0, 1)
    return .05 + .13 * t**1.3 + (fbm(x * 3 + 9, z * 3, 3, 2) - .5) * .022 * tron(0, .12, z)
def hat(x, z, co, seed):
    """Hạt tròn: trả về độ cao, độ dốc và màu ngẫu nhiên của hạt gần nhất."""
    u, v = (x * .83 + z * .56) / co, (z * .83 - x * .56) / co; iu, iv = np.floor(u), np.floor(v)
    best = np.full(u.shape, 9., 'f4'); dx0 = np.zeros_like(best); dy0 = np.zeros_like(best); mau = np.zeros_like(best)
    r = np.random.default_rng(seed).random((3, 1024, 1024)).astype('f4')
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            ci, cj = (iu + a).astype(int) % 1024, (iv + b).astype(int) % 1024
            dx, dy = u - (iu + a + .02 + .96 * r[0][cj, ci]), v - (iv + b + .02 + .96 * r[1][cj, ci])
            d = dx * dx + dy * dy; m = d < best
            best = np.where(m, d, best); dx0 = np.where(m, dx, dx0); dy0 = np.where(m, dy, dy0); mau = np.where(m, r[2][cj, ci], mau)
    return np.sqrt(best), dx0 * .83 - dy0 * .56, dy0 * .83 + dx0 * .56, mau
def nuoc(u, v):
    """Màu nước ở vách sau, sáng phía trên giữa, sẫm dần xuống dưới."""
    tren, giua, duoi = np.array([.40, .69, .70]), np.array([.13, .43, .48]), np.array([.045, .25, .31])
    c = tren + (giua - tren) * tron(-.05, .45, v)[..., None]; c = c + (duoi - c) * tron(.3, 1.05, v)[..., None]
    sang = np.exp(-((u - .56) / .34)**2 - ((v + .1) / .55)**2)[..., None]
    return c + sang * np.array([.24, .20, .17]) - (np.abs(u - .55)**2)[..., None] * np.array([.10, .24, .22])
def ve(loai):
    w, h = W * SS // 1, H * SS // 1
    X, Y = np.meshgrid((np.arange(w, dtype='f4') + .5) / w, (np.arange(h, dtype='f4') + .5) / h)
    sx, sy = (X - .5) * ASP, 1 - Y                 # điểm trên mặt kính trước
    dx, dy = sx / D, (sy - MAT) / D                # tia: x = sx + dx*z, y = sy + dy*z
    # vách sau
    zb = np.full_like(sx, SAU)
    with np.errstate(divide='ignore', invalid='ignore'):
        zs = np.where(np.abs(dx) > 1e-6, (ASP / 2 - np.abs(sx)) / np.abs(dx), 9)
        zt = np.where(dy > 1e-6, (NUOC - sy) / dy, 9)
    # nền: dò từ trước ra sau
    zf = np.full_like(sx, 9.); N = 26
    for i in range(N + 1):
        z = SAU * i / N; m = (zf > 8) & (sy + dy * z <= cao(sx + dx * z, np.float32(z))); zf[m] = z
    duoi = zf < 8; lo = np.maximum(zf - SAU / N, 0); hi = zf.copy()
    for _ in range(6):
        mid = (lo + hi) / 2; m = sy + dy * mid <= cao(sx + dx * mid, np.minimum(mid, SAU)); hi = np.where(m, mid, hi); lo = np.where(m, lo, mid)
    zf = np.where(duoi, hi, 9)
    cat_truoc = sy <= cao(sx, np.float32(0))       # lát cắt nền sát kính
    u, v = sx + dx * SAU, sy + dy * SAU
    img = nuoc(np.clip(u / ASP + .5, -.2, 1.2), 1 - v)
    ben = zs < SAU
    ys = sy + dy * np.where(ben, zs, 0)
    # vách bên phản chiếu nước trong hồ, tối hơn và có mép sáng ở góc
    pc = nuoc(np.clip(.5 + np.sign(sx) * (.5 - (SAU - zs) * .35), 0, 1), 1 - ys) * (.70 + .22 * (zs / SAU))[..., None]
    img = np.where(ben[..., None], pc, img)
    goc = np.exp(-np.abs(np.abs(u) - ASP / 2) / .0028) ; img += goc[..., None] * np.array([.05, .11, .11])
    img *= 1 - .22 * np.exp(-np.abs(np.abs(u) - ASP / 2) / .05)[..., None]
    # mặt nước nhìn từ dưới lên
    mt = (sy > NUOC - .0) | (zt < np.minimum(zs, SAU))
    zz = np.clip(zt, 0, SAU); xt = sx + dx * zz
    song = fbm(xt * 9 + 20, zz * 26 + fbm(xt * 5, zz * 9, 31) * 3, 40, 3)
    pt = nuoc(np.clip(xt / ASP + .5, 0, 1), np.full_like(xt, .16)) * (.86 + .34 * song)[..., None] + (tron(.55, .8, song) * np.exp(-((xt - .1) / .42)**2))[..., None] * np.array([.30, .30, .27])
    img = np.where(mt[..., None], pt, img)
    # nền
    zc = np.where(duoi, zf, 0); x = sx + dx * zc; e = .004
    nx, nz = (cao(x + e, zc) - cao(x - e, zc)) / (2 * e), (cao(x, zc + e) - cao(x, zc - e)) / (2 * e)
    if loai == 'cat':
        co, k = .0036, .34; a, b = np.array([.78, .69, .54]), np.array([1.06, 1.0, .87])
    else:
        co, k = .0085, 1.0; a, b = np.array([.13, .10, .08]), np.array([.34, .26, .20])
    xx, yy = np.where(cat_truoc, sx, x), np.where(cat_truoc, -sy, zc)
    d, gx, gz, m1 = hat(xx + 3, yy + 3, co, 11); _, _, _, m2 = hat(xx + 7, yy + 5, co * 3.1, 12)
    mau = a + (b - a) * np.clip(.18 + .5 * m1 + .22 * m2 + .35 * (fbm(xx * 5, yy * 7, 60) - .5), 0, 1)[..., None]
    if loai == 'cat': mau = np.where((m1 > .98)[..., None], mau * np.array([.55, .5, .48]), mau)
    anh = .92 - k * (gx * .30 - gz * .55) - nx * .9 - nz * .15 - .55 * k * tron(.45, .85, d)
    if loai != 'cat': anh += .35 * np.exp(-((gx + .12)**2 + (gz - .22)**2) / .018)
    sang = .74 + .42 * np.exp(-((x - .1) / .52)**2 - ((zc - .38) / .42)**2)
    ria = (1 - .45 * np.exp(-(ASP / 2 - np.abs(x)) / .035)) * (1 - .45 * np.exp(-(SAU - zc) / .05))
    san = mau * (np.clip(anh, .12, 1.5) * sang * ria)[..., None]
    mu = (1 - np.exp(-(zc + .05) * (.42 if loai == 'cat' else .38)))[..., None]
    san = san * np.array([1.0, .98, .95]); san = san * (1 - mu) + np.array([.20, .52, .55]) * (.55 + .5 * sang[..., None]) * mu
    img = np.where((duoi & (zf < zs))[..., None], san, img)
    # lát cắt sát kính: sẫm dần xuống đáy, mép trên sáng
    cat0 = cao(sx, np.float32(0)); sau0 = np.clip((cat0 - sy) / .05, 0, 1)
    lc = mau * (np.clip(anh, .2, 1.4) * (.80 - .30 * sau0) + .0)[..., None] * np.array([.88, .97, .95])
    lc += (np.exp(-np.abs(cat0 - sy) / .0016) * .10)[..., None]
    img = np.where(cat_truoc[..., None], lc, img)
    # khoảng hở trên mặt nước và đường mép nước
    hoi = sy > NUOC
    tr = np.array([.74, .86, .84]) * (1 - .25 * tron(.96, 1, sy))[..., None] + (X[..., None] - .5) * .04
    img = np.where(hoi[..., None], tr, img)
    img += (np.exp(-np.abs(sy - NUOC) / .0022) * .42)[..., None]; img *= 1 - (np.exp(-np.abs(sy - NUOC + .009) / .004) * .28)[..., None]
    toi = 1 - .30 * np.clip(((X - .5) / .62)**4 + ((Y - .42) / .75)**4, 0, 1); img = img * np.where(hoi, 1, toi)[..., None]
    img = np.clip(img, 0, 1).reshape(H, SS, W, SS, 3).mean((1, 3))
    img += (rng.random(img.shape) - .5) / 90       # hạt mịn, khỏi sọc màu
    Image.fromarray((np.clip(img, 0, 1) * 255).astype('u1')).save(THU or RA / f'nen-{loai}.jpg', quality=90, subsampling=0)
ve(sys.argv[1])
