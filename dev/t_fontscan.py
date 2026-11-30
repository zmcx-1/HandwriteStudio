# -*- coding: utf-8 -*-
"""扫描本机字体：谁能提供 ∫ ∮ ∑ ∏ √ ∞ ≤ ∑ 这些数学大符号，且是手写风格"""
import glob
import os
from fontTools.ttLib import TTFont

NEED = "∫∮∬∑∏√∞≤≥≠≈πθαβΔ∂→±×÷∈∪∩∴∵⟨⟩"
FONT_DIRS = [r"C:\Windows\Fonts", os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Fonts")]

HAND_HINT = ("hand", "script", "comic", "chalk", "caveat", "ink", "bradley",
             "print", "cally", "cursive", "sketch", "note", "letter")

rows = []
for d in FONT_DIRS:
    for p in glob.glob(os.path.join(d, "*.ttf")) + glob.glob(os.path.join(d, "*.otf")) + \
             glob.glob(os.path.join(d, "*.ttc")):
        try:
            f = TTFont(p, lazy=True, fontNumber=0)
            cm = set()
            for t in f["cmap"].tables:
                cm |= set(t.cmap.keys())
            have = [c for c in NEED if ord(c) in cm]
            name = os.path.basename(p).lower()
            hand = any(h in name for h in HAND_HINT)
            if len(have) >= 6 or hand:
                rows.append((len(have), hand, os.path.basename(p), "".join(have)))
            f.close()
        except Exception:
            continue

rows.sort(key=lambda r: (-r[1], -r[0]))
for n, hand, name, have in rows:
    print(f"{'[手写?]' if hand else '       '} {n:2d} {name:28s} {have}")
