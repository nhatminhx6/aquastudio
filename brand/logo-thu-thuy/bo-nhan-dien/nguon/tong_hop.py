from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import sys
K=Path(__file__).resolve().parent.parent
f=ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf",20)
rows=[["logo-doc","avatar","avatar-nen-toi","avatar-co-chu","icon-nho"],["logo-ngang","logo-ngang-nen-toi","facebook-bia","facebook-bia-nen-toi"],["story","khung-bai-dang","watermark-trang","con-dau"]]
s=Image.new("RGB",(1840,1330),"white");d=ImageDraw.Draw(s);y=20
for r,H in zip(rows,(400,190,560)):
    x=20
    for n in r:
        m=Image.open(K/f"{n}.png").convert("RGBA");m.thumbnail((430,H))
        t=Image.new("RGBA",m.size,(92,120,112,255) if m.getpixel((0,0))[3]==0 else (255,255,255,255));t.alpha_composite(m)
        if n in("avatar","avatar-nen-toi","avatar-co-chu"):
            k=Image.new("L",m.size,0);ImageDraw.Draw(k).ellipse((0,0,m.width-1,m.height-1),fill=255);t.putalpha(k)
        t=t.resize((int(t.width*.82),int(t.height*.82))) if r is rows[0] else t
        s.paste(t,(x,y),t);d.text((x,y+t.height+6),n,font=f,fill="#555");x+=t.width+22
    y+=H+45
s.save(K/"tong-hop.png")
