# -*- coding: utf-8 -*-
"""把候选字体里的数学符号排成一张对照图，肉眼挑"""
from PIL import Image, ImageDraw, ImageFont

FONTS = [
    (r"C:\Windows\Fonts\segoepr.ttf", "Segoe Print"),
    (r"C:\Windows\Fonts\Inkfree.ttf", "Ink Free"),
    (r"C:\Windows\Fonts\comic.ttf", "Comic Sans MS"),
    (r"C:\Windows\Fonts\FRSCRIPT.TTF", "Freestyle Script"),
    (r"C:\Windows\Fonts\LHANDW.TTF", "Lucida Handwriting"),
    (r"C:\Windows\Fonts\SCRIPTBL.TTF", "Script MT Bold"),
    (r"C:\Windows\Fonts\BRUSHSCI.TTF", "Brush Script"),
    (r"C:\Windows\Fonts\PRISTINA.TTF", "Pristina"),
    (r"C:\Windows\Fonts\Gabriola.ttf", "Gabriola"),
    (r"C:\Windows\Fonts\SEGOESC.TTF", "Segoe Script"),
]
SAMPLE = "∫∮∑∏√∞≤≥≠≈πθαβΔ∂→±×÷ x²+y² 0 2 π"

W, H = 2000, 190 * len(FONTS) + 120
img = Image.new("RGB", (W, H), (252, 251, 247))
d = ImageDraw.Draw(img)
try:
    label_font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 34)
except Exception:
    label_font = ImageFont.load_default()

y = 40
d.text((40, 10), "候选数学符号字体对照（大小统一 84px）", font=label_font, fill=(20, 20, 20))
y = 80
for path, name in FONTS:
    try:
        f = ImageFont.truetype(path, 84)
    except Exception as e:
        d.text((40, y), f"{name}: {e}", font=label_font, fill=(200, 0, 0))
        y += 190
        continue
    d.text((40, y), name, font=label_font, fill=(150, 150, 150))
    d.text((40, y + 48), SAMPLE, font=f, fill=(25, 24, 22))
    y += 190

img.save("t_fontpick.png")
print("ok", img.size)
