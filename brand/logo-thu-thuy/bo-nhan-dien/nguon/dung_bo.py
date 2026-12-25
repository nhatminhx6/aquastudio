"""Dựng bộ nhận diện Thu Thủy từ hinh.png, ca.png, hinh-trang.png bằng Chrome headless."""
import subprocess, tempfile, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import vtracer
N = Path(__file__).resolve().parent; K = N.parent
CH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
KEM, NAU, DO = "#F6F3E9", "#3A1D14", "#A8321F"
for n in ("hinh", "ca", "hinh-trang"):
    vtracer.convert_image_to_svg_py(str(N / f"{n}.png"), str(N / f"{n}.svg"), colormode="color", mode="spline", filter_speckle=8, color_precision=7, layer_difference=8, corner_threshold=70, length_threshold=5, splice_threshold=60, path_precision=2)
FONT = "https://fonts.googleapis.com/css2?family=Charm:wght@400;700&family=Josefin+Sans:wght@300;400;600&display=block"
CSS = """*{box-sizing:border-box}body{margin:0}.p{position:relative;overflow:hidden;display:flex;align-items:center;justify-content:center}
.t{font:700 1em/1.25 Charm;white-space:nowrap}.w{display:inline-flex;align-items:center;gap:.16em}
.d{font:.25em/1.12 'Songti SC';width:1.42em;padding:.2em 0;border-radius:.16em;text-align:center;margin-top:1.2em}
.s{font:400 .165em/1.4 'Josefin Sans';letter-spacing:.3em;margin:1.5em -.3em 0 0;white-space:nowrap}.col{display:flex;flex-direction:column;align-items:center}.g{font:400 1em/1.5 Charm;white-space:nowrap}"""
def chu(size, c=NAU, sub="#7A5545", seal=DO, sc=KEM, tag=True):
    return f'<div class="col" style="font-size:{size}px;color:{c}"><div class="w"><div class="t">Thu Thủy</div><div class="d" style="background:{seal};color:{sc}">秋<br>水</div></div>' + (f'<div class="s" style="color:{sub}">CÁ CẢNH &amp; THỦY SINH</div>' if tag else "") + "</div>"
def h(px, n="hinh.png", x=""):
    return f'<img src="{n}" style="height:{px}px;{x}">'
SLO = '<div class="g" style="font-size:{}px;color:{}">Thủy tĩnh ngư nhàn, tâm tự an</div>'
LINK = '<div style="font:600 78px/1.3 Josefin Sans;color:#fff;text-align:center;white-space:nowrap;margin-top:34px">facebook.com/thuthuyaqua<br>thuthuyaqua.vn</div>'
doc = lambda *a, **k: f'<div class="col" style="gap:70px">{h(1450)}{chu(330, *a, **k)}</div>'
ngang = lambda *a, **k: f'<div style="display:flex;align-items:center;gap:90px">{h(820)}{chu(330, *a, **k)}</div>'
cd = dict(c=KEM, sub="#E3C9A6")
A = {
 "logo-doc": (2000, 2400, KEM, doc()), "logo-doc-nen-trong": (2000, 2400, None, doc()),
 "logo-ngang": (2400, 1000, KEM, ngang()), "logo-ngang-nen-trong": (2400, 1000, None, ngang()),
 "logo-ngang-nen-toi": (2400, 1000, NAU, ngang(**cd)),
 "avatar": (1080, 1080, KEM, h(800)), "avatar-nen-toi": (1080, 1080, NAU, h(800)),
 "avatar-co-chu": (1080, 1080, KEM, f'<div class="col" style="gap:18px;margin-top:-10px">{h(590)}{chu(150, tag=False)}</div>'),
 "icon-nho": (512, 512, KEM, h(420, "ca.png")),
 "facebook-bia": (1640, 624, KEM, f'<div style="display:flex;align-items:center;gap:80px">{h(500)}<div class="col" style="gap:26px">{chu(170)}{SLO.format(38, "#7A5545")}</div></div>'),
 "facebook-bia-nen-toi": (1640, 624, NAU, f'<div style="display:flex;align-items:center;gap:80px">{h(500)}<div class="col" style="gap:26px">{chu(170, **cd)}{SLO.format(38, "#E3C9A6")}</div></div>'),
 "khung-bai-dang": (1080, 1080, None, f'<div style="position:absolute;left:0;right:0;bottom:0;height:150px;background:{KEM};display:flex;align-items:center;justify-content:space-between;padding:0 44px"><div style="display:flex;align-items:center;gap:22px">{h(124)}{chu(66, tag=False)}</div><div style="font:400 21px \'Josefin Sans\';letter-spacing:5px;color:#7A5545">CÁ CẢNH &amp; THỦY SINH</div></div>'),
 "story": (1080, 1920, KEM, f'<div class="col" style="gap:60px">{h(960)}{chu(190)}{SLO.format(50, "#7A5545")}</div>'),
 "watermark-trang": (1600, 620, None, f'<div style="display:flex;align-items:center;gap:60px">{h(540, "hinh-trang.png")}<div class="col">{chu(230, c="#fff", seal="#fff", sc="#333", tag=False)}{LINK}</div></div>'),
 "con-dau": (600, 900, None, f'<div style="background:{DO};color:{KEM};font:340px/1.12 \'Songti SC\';width:480px;padding:40px 0;border-radius:50px;text-align:center">秋<br>水</div>'),
}
def page(w, ht, bg, body):
    return f'<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="{FONT}"><style>{CSS}@page{{size:{w}px {ht}px;margin:0}}</style><div class="p" style="width:{w}px;height:{ht}px;{"background:" + bg if bg else ""}">{body}</div>'
def shot(it):
    n, (w, ht, bg, body) = it
    f = N / f"_{n}.html"; f.write_text(page(w, ht, bg, body)); prof = tempfile.mkdtemp()
    out = [f"--window-size={w},{ht}", f"--screenshot={K / (n + '.png')}"]
    if n.startswith("PDF"): out = ["--no-pdf-header-footer", f"--print-to-pdf={K / (n[4:] + '.pdf')}"]
    r = subprocess.run([CH, "--headless", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1", "--default-background-color=00000000", f"--user-data-dir={prof}", "--virtual-time-budget=6000", *out, f.as_uri()], capture_output=True, text=True, timeout=50)
    f.unlink(); shutil.rmtree(prof, ignore_errors=True)
    return n, r.stderr.strip().splitlines()[-1:] if r.returncode else "ok"
v = lambda b: b.replace("hinh.png", "hinh.svg")
jobs = dict(A); jobs["PDF-logo-doc-in-an"] = (2000, 2400, None, v(doc())); jobs["PDF-logo-ngang-in-an"] = (2400, 1000, None, v(ngang()))
if len(sys.argv) > 1: jobs = {k: x for k, x in jobs.items() if k in sys.argv[1:]}
with ThreadPoolExecutor(4) as ex:
    for r in ex.map(shot, jobs.items()): print(*r)
