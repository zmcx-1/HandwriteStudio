# -*- coding: utf-8 -*-
"""生成希腊字母在各字体下的对照图，用来挑「最像同一个人写的」"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw

import hwmath as h

SAMPLE = "π θ Δ α β σ φ ω λ μ ∫ ∑ √ ∞"
SIZE = 96
PAD = 30
ROW_H = 160
W = 2400

fonts = []
for p in h.FB.paths:
    fonts.append((p.rsplit("\\", 1)[-1], p))

# 只保留真含希腊字母的 + 正文默认那支
keep = []
for name, p in fonts:
    cm = h._cmap_of(p)
    has = all(ord(c) in cm for c in "πθΔ")
    keep.append((name, p, has))

H = ROW_H * len(keep) + PAD * 2
img = Image.new("RGB", (W, H), (255, 252, 245))
d = ImageDraw.Draw(img)

for i, (name, p, has) in enumerate(keep):
    y = PAD + i * ROW_H
    label = f"{name}  {'希腊OK' if has else '缺希腊←回退'}".encode("ascii", "replace").decode()
    tag = ImageFont_or_default = None
    try:
        f = h.ImageFont.truetype(p, SIZE)
        d.text((PAD, y), SAMPLE, font=f, fill=(40, 36, 33))
    except Exception as e:
        d.text((PAD, y), f"ERR {e}", fill=(200, 0, 0))
    d.text((PAD, y + SIZE + 10), label, fill=(120, 120, 120))

out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                  "out", "_greek_compare.png")
os.makedirs(os.path.dirname(out), exist_ok=True)
img.save(out)
print(out)
