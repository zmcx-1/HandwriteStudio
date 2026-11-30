# -*- coding: utf-8 -*-
"""实测每个数学符号到底能不能画出来，生成 docs/SYMBOLS.md

做法：每个符号单独画到一张小白图，数非白像素。像素太少 = 画不出来（空字形）。
同时测两种写法：LaTeX 命令（\\forall）和直接 Unicode 字符（∀）。
"""
from __future__ import annotations

import os
import random
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import hwmath as h
from hwmath import FB, build_paragraph_items, draw_box

FB.set_primary("云烟")

W = H = 160
S = 90.0


def ink_of(tex: str) -> int:
    """这段公式单独画出来有多少个非白像素"""
    img = Image.new("RGB", (W, H), (255, 255, 255))
    items = build_paragraph_items(tex, 1.0, None, 0.0, 0.0)
    math_items = [it for it in items if it.kind == "math"]
    if not math_items:
        return 0
    box = math_items[0].box
    if box.w * S > W - 8:
        return 0
    rng = random.Random(1)
    draw_box(img, box, W / 2 - box.w * S / 2, H / 2 + box.asc * S / 2,
             S, (0, 0, 0), 0.0, rng, angle_sigma=0)
    px = img.convert("L").load()
    return sum(1 for y in range(H) for x in range(W) if px[x, y] < 200)


def ok(tex: str, floor: int = 12) -> bool:
    try:
        return ink_of(tex) >= floor
    except Exception:
        return False


# ---- 收集候选 ----
# 1) LaTeX 命令 → 字符
latex_map = {}
for cmd, ch in h.SYMBOL.items():
    latex_map.setdefault(cmd.strip(), ch)
for cmd, ch in h.GREEK.items():
    latex_map.setdefault(cmd, ch)
for cmd, ch in h.BIGOP.items():
    latex_map.setdefault(cmd, ch)

# 2) 直接字符：ASCII 数学 + 常见 Unicode 符号
DIRECT = ("+-=<>()[]{}|/,.:;!?" "±×÷·≤≥≠≈≡∝∞" "∈∉⊂⊆∪∩∅∀∃¬∧∨→←↔⇒⇐⇔"
          "∴∵∂∇△□∠⊥∥°′″" "∑∏∫∬∮⋃⋂" "…⋯⋮" "⊕⊗⊙" "αβγδεζηθλμπρστφχψω"
          "ΓΔΘΛΞΠΣΦΨΩ" "√")

GROUPS = [
    ("希腊字母", lambda c: c in h.GREEK),
    ("大运算符", lambda c: c in h.BIGOP),
    ("集合与逻辑", lambda c: c in {"in", "notin", "subset", "subseteq", "cup", "cap",
                                  "emptyset", "forall", "exists", "neg", "land", "lor"}),
    ("关系与比较", lambda c: c in {"le", "leq", "ge", "geq", "ne", "neq", "approx",
                                  "equiv", "sim", "propto"}),
    ("箭头", lambda c: c in {"to", "rightarrow", "leftarrow", "Rightarrow", "Leftarrow",
                             "leftrightarrow", "implies", "iff"}),
    ("运算与修饰", lambda c: c in {"times", "div", "pm", "mp", "cdot", "ast", "circ",
                                    "prime", "prime2", "angle", "perp", "parallel"}),
    ("其他", lambda c: True),
]


def group_of(cmd: str) -> str:
    for name, test in GROUPS:
        if test(cmd):
            return name
    return "其他"


# ---- 实测 ----
print("测量 LaTeX 命令...")
latex_rows = []
for cmd, ch in sorted(latex_map.items()):
    latex_rows.append((cmd, ch, ok(f"$\\{cmd}$")))

print("测量直接字符...")
direct_rows = []
for ch in DIRECT:
    direct_rows.append((ch, hex(ord(ch)), ok(f"${ch}$")))

print("测量 BIGOP / 分式 / 根号 结构...")
STRUCT = {
    r"\frac{a}{b}": r"$\frac{a}{b}$",
    r"\sqrt{x}": r"$\sqrt{x}$",
    r"\sqrt[3]{x}": r"$\sqrt[3]{x}$",
    r"x^2": r"$x^2$",
    r"x_0": r"$x_0$",
    r"\sum_{i=1}^{n}": r"$\sum_{i=1}^{n}$",
    r"\int_a^b": r"$\int_a^b$",
    r"\iint_D": r"$\iint_D$",
    r"\left(...\right)": r"$\left(x\right)$",
}
struct_rows = []
for label, tex in STRUCT.items():
    items = build_paragraph_items(tex, 1.0, None, 0.0, 0.0)
    mi = [it for it in items if it.kind == "math"]
    good = False
    if mi:
        img = Image.new("RGB", (W, H), (255, 255, 255))
        draw_box(img, mi[0].box, 10, H / 2, S, (0, 0, 0), 0.0,
                 random.Random(1), angle_sigma=0)
        px = img.convert("L").load()
        good = sum(1 for y in range(H) for x in range(W) if px[x, y] < 200) > 60
    struct_rows.append((label, good))

# ---- 输出 ----
lines = []
lines.append("# 支持的数学符号对照表\n")
lines.append("> 本表由 `dev/gen_symbol_table.py` **实测生成**——每个符号都真的渲染一次，")
lines.append("> 数像素判断有没有画出来，不是抄代码里的列表。\n")
lines.append("用法：`$...$` 里既可以写 LaTeX 命令（`\\forall`），也可以直接打字符（`∀`）。")
lines.append("直接打字符更省事，但**要确保 txt 存成 UTF-8 编码**。\n")

lines.append("---\n")
lines.append("## 一、LaTeX 命令写法\n")
for grp, _test in GROUPS:
    rows = [(c, ch2, g) for c, ch2, g in latex_rows if group_of(c) == grp]
    if not rows:
        continue
    lines.append(f"### {grp}\n")
    lines.append("| 写法 | 符号 | 渲染 |")
    lines.append("|---|---|---|")
    for cmd, ch2, good in rows:
        mark = "✅" if good else "❌"
        lines.append(f"| `\\{cmd}` | {ch2} | {mark} |")
    lines.append("")

lines.append("\n---\n")
lines.append("## 二、直接输入 Unicode 字符\n")
lines.append("| 字符 | 码位 | 能否渲染 |")
lines.append("|---|---|---|")
for ch, code, good in direct_rows:
    mark = "✅" if good else "❌"
    lines.append(f"| {ch} | `{code.upper().replace('0X', 'U+')}` | {mark} |")

lines.append("\n---\n")
lines.append("## 三、结构写法\n")
lines.append("| 写法 | 能否渲染 |")
lines.append("|---|---|")
for label, good in struct_rows:
    lines.append(f"| `{label}` | {'✅' if good else '❌'} |")

lines.append("\n---\n")
lines.append("## 四、关于 UTF-8 编码\n")
lines.append("`txt` 必须存成 **UTF-8**。Windows 记事本另存时右下角选「UTF-8」，")
lines.append("用 VS Code 的话右下角状态栏点一下编码，选 `Save with Encoding → UTF-8`。\n")
lines.append("程序读取时用的是 `utf-8-sig`，**带 BOM 的 UTF-8 也能读**，不会出现乱码开头。\n")
lines.append("如果存成了 GBK（Windows 默认可能是这个），中文会整个乱掉或报错。\n")

body = "\n".join(lines)
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "docs", "SYMBOLS.md")
os.makedirs(os.path.dirname(out), exist_ok=True)
with open(out, "w", encoding="utf-8") as f:
    f.write(body)

bad = [f"\\{c} ({ch})" for c, ch, g in latex_rows if not g]
bad_d = [ch for ch, _, g in direct_rows if not g]
print(f"\n写出 {out}")
print(f"LaTeX 命令 {len(latex_rows)} 个，坏 {len(bad)}：{', '.join(bad) if bad else '无'}")
print(f"直接字符 {len(direct_rows)} 个，坏 {len(bad_d)}：{''.join(bad_d) if bad_d else '无'}")
