"""Tách nền mẫu đã chốt thành PNG trong suốt: hình đủ, riêng con cá, và bản trắng một màu."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as nd
K = Path(__file__).resolve().parent
im = Image.open(sys.argv[1]).convert("RGB").resize((3072, 3072), Image.LANCZOS)
a = np.asarray(im).astype(float)
bg = np.median(a[2700:3000, 200:600].reshape(-1, 3), 0)
dist = np.sqrt(((a - bg) ** 2).sum(2))
al = np.clip((dist - 9) / 42, 0, 1)
solid = nd.binary_dilation(nd.binary_opening(dist > 110, iterations=4), iterations=9)  # gọt viền sáng quanh lá và cá
al = np.where(solid, np.clip((dist - 75) / 70, 0, 1), al)
al = np.where(nd.binary_fill_holes(nd.binary_erosion(dist > 110, iterations=5)), 1, al)
lab, n = nd.label(al > .15)
size = nd.sum(np.ones_like(lab), lab, range(1, n + 1))
keep = np.isin(lab, [i + 1 for i, s in enumerate(size) if s > 1500])
al *= nd.binary_dilation(keep, iterations=3)
rgb = np.clip((a - bg * (1 - al[..., None])) / np.maximum(al[..., None], .05), 0, 255)
def save(alpha, color, name, box=None):
    o = Image.fromarray(np.dstack([color, alpha * 255]).astype("uint8"), "RGBA")
    o = o.crop(box or o.getbbox()); o.save(K / name); print(name, o.size)
ys, xs = np.where(al > .2); p = 12
box = (xs.min() - p, ys.min() - p, xs.max() + p, ys.max() + p)
save(al, rgb, "hinh.png", box)
big = [(i + 1, s) for i, s in enumerate(size) if s > 1500]
cy = {i: nd.center_of_mass(lab == i)[0] for i, _ in big}
print([(i, int(s), int(cy[i])) for i, s in big])
fish = max((i for i, s in big if s > 60000), key=lambda i: cy[i])
fm = nd.binary_dilation(lab == fish, iterations=3)
fy, fx = np.where(fm)
save(al * fm, rgb, "ca.png", (fx.min() - p, fy.min() - p, fx.max() + p, fy.max() + p))
# một màu: khoét gân lá và đốm sáng, giữ gợn nước
strong = nd.binary_fill_holes(nd.binary_opening(dist > 110, iterations=2))
light = np.clip((a[..., 2] - 105) / 40, 0, 1) * nd.binary_erosion(strong, iterations=6)
save(al * (1 - light), np.full_like(a, 255), "hinh-trang.png", box)
