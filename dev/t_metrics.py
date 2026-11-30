# -*- coding: utf-8 -*-
"""量各手写字体里公式常用字符的 advance（em），判断公式为何被压窄"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hwmath import FB, REF_SIZE

CHARS = "xfAn0123456789+-=()[]{}|.,<>αβγδεθλμπσφωΔ∑∫√∞→"

for i, p in enumerate(FB.paths):
    name = p.rsplit("\\", 1)[-1]
    f = FB.ref[i]
    vals = []
    for c in CHARS:
        try:
            vals.append((c, f.getlength(c) / REF_SIZE))
        except Exception:
            vals.append((c, -1))
    print(f"[{i}] {name}")
    print("   ", " ".join(f"{c}:{v:.2f}" for c, v in vals))
    asc, desc = f.getmetrics()
    print(f"    asc={asc/REF_SIZE:.2f} desc={desc/REF_SIZE:.2f}")
