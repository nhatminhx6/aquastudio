"""Gen logo Thu Thủy qua Space Hugging Face miễn phí (Z-Image-Turbo, không token), rồi ghép chữ.

Chạy: python gen_logo.py prompts.json [--dry-run]
prompts.json: [{"id": "1", "seed": 101, "prompt": "..."}, ...]  (tối đa 3)
Kết quả: hang-ngay/<ngày>/<id>.png, <id>-chu.png và sheet.png. Hết quota thì dừng, không thử lại.
"""
import datetime, json, shutil, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

INK = (48, 49, 54)

def font(n):
    return ImageFont.truetype("/System/Library/Fonts/Supplemental/Georgia.ttf", n)

def wordmark(src, dst):
    a = Image.open(src).convert("RGB")
    im = Image.new("RGB", (1024, 1200), a.getpixel((40, 980)))
    im.paste(a, (0, 0))
    d, f, sp, t = ImageDraw.Draw(im), font(104), 9, "Thu Thủy"
    x = (1024 - sum(d.textlength(c, font=f) + sp for c in t) + sp) / 2
    for c in t:
        d.text((x, 985), c, font=f, fill=INK)
        x += d.textlength(c, font=f) + sp
    im.save(dst)

def main():
    jobs = json.loads(Path(sys.argv[1]).read_text())[:3]
    for j in jobs:
        assert j["prompt"] and str(j["id"]).isalnum() and int(j["seed"]) >= 0
    out = Path(__file__).resolve().parent / "hang-ngay" / datetime.date.today().isoformat()
    if "--dry-run" in sys.argv:
        print("OK", len(jobs), "prompt ->", out)
        return
    from gradio_client import Client
    out.mkdir(parents=True, exist_ok=True)
    client, done = Client("Tongyi-MAI/Z-Image-Turbo", verbose=False), []
    for j in jobs:
        raw, chu = out / f"{j['id']}.png", out / f"{j['id']}-chu.png"
        if not raw.exists():
            try:
                r = client.predict(prompt=j["prompt"], resolution="1024x1024 ( 1:1 )", seed=int(j["seed"]), steps=9,
                                   shift=3.0, random_seed=False, gallery_images=[], api_name="/generate")
            except Exception as e:
                print("DỪNG:", str(e)[:300])
                break
            shutil.copy(r[0][0]["image"], raw)
        wordmark(raw, chu)
        done.append((str(j["id"]), chu))
        print("xong", chu)
    if done:
        s = Image.new("RGB", (len(done) * 532 + 20, 680), "white")
        d = ImageDraw.Draw(s)
        for i, (n, p) in enumerate(done):
            s.paste(Image.open(p).resize((512, 600)), (20 + i * 532, 20))
            d.text((270 + i * 532, 632), n, font=font(28), fill=INK)
        s.save(out / "sheet.png")
        print("sheet", out / "sheet.png")
    print(f"KẾT QUẢ {len(done)}/{len(jobs)}")

main()
