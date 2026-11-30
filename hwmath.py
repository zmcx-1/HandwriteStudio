# -*- coding: utf-8 -*-
"""
hwmath.py — 手写风「正文 + LaTeX 公式」渲染器
===========================================
复刻「手写模拟器 v2.2」的视觉：同一套手写字体 + 逐字随机旋转/位移/字号抖动，
但额外支持数学公式排版（分数、根号、上下标、大算子、伸缩括号、cases 等）。

坐标单位：em（1em = 当前字号）。基线 y=0，向下为正。
"""
from __future__ import annotations

import math
import os
import random
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

# ----------------------------------------------------------------------------
# 字体
# ----------------------------------------------------------------------------

from asset_paths import FONT_FILES, font_path

FONT_PATH = font_path("李国夫手写体")

REF_SIZE = 200  # 量度量用的参考字号

# 系统手写风字体：专供 ∫ ∑ ∮ √ ≤ 等大符号
HAND_FONT_DIR = r"C:\Windows\Fonts"
HAND_FONT_FILES = [
    "segoepr.ttf", "segoeprb.ttf", "segoesc.ttf", "segoescb.ttf",
    "comic.ttf", "comicbd.ttf", "LHANDW.TTF", "SCRIPTBL.TTF",
    "FRSCRIPT.TTF", "PRISTINA.TTF", "BRUSHSCI.TTF",
]
BIGMATH = set("∫∬∮∑∏√∞≤≥≠≈±×÷∂→⇒∈∪∩∴∵αβγδθλμπσφωΔΓΘΛΠΣΦΨΩ")
GREEK_CHARS = set(
    "αβγδεζηθικλμνξοπρστυφχψω"
    "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"
)
# 希腊字母固定走义启手写体（青叶/云烟没有希腊字形，李国夫的希腊字母是印刷感）
GREEK_FONT_NAME = "义启"
DEFAULT_MATH_FONT = "segoepr.ttf"
HAND_STROKES = False


def use_hand_strokes(flag: bool = True):
    """True = ∫∑√ 用手绘笔画；False = 用 math-font 字体"""
    global HAND_STROKES
    HAND_STROKES = bool(flag)


# 字形位图缓存（key: (字体索引, 字号, 字) -> (位图, 偏移)），换字体时清空
_BBOX = {}

# 字形轮廓有效性缓存（key: (字体索引, 字) -> bool），用来避开空字形
_OUTLINE_CACHE = {}


class FontBook:
    """主字体 + 逐字回退（缺符号的字自动换一个覆盖它的手写体）"""

    def __init__(self, paths=None):
        self.paths = paths or [
            FONT_PATH,
            FONT_PATH.replace("李国夫手写体", "青叶手写体"),
            FONT_PATH.replace("李国夫手写体", "云烟体"),
            FONT_PATH.replace("李国夫手写体", "义启手写体"),
        ]
        self.cmaps = [_cmap_of(p) for p in self.paths]
        self.cache = {}
        self.force = None          # 强制指定字体索引（排版公式时用）
        self.math_idx = -1         # 大符号优先用的字体索引
        self.ref = [self.get(i, REF_SIZE) for i in range(len(self.paths))]
        # 系统符号字体兜底：手写体里普遍缺 ∀ ∃ ⇒ ⊆ ¬ ∂ ∇ 这些，
        # 缺的时候用 Segoe UI Symbol（Windows 自带）画，至少不变成空白。
        self.sym_idx = -1
        self._load_symbol_fallback()
        self.asc_em = self.ref[0].getmetrics()[0] / REF_SIZE
        self.desc_em = self.ref[0].getmetrics()[1] / REF_SIZE
        # 默认不启用 math-font：∫∑√ 跟正文同一支手写笔，--math-font 显式给了才切
        self.math_idx = -1

    def _symbol_candidates(self):
        """系统里的符号字体（按优先顺序）"""
        win = os.environ.get("WINDIR") or r"C:\Windows"
        fonts = os.path.join(win, "Fonts")
        return [os.path.join(fonts, n) for n in ("seguisym.ttf", "cambria.ttc")]

    def _load_symbol_fallback(self):
        """把系统符号字体加到最后（换字体时不参与重排）"""
        for p in self._symbol_candidates():
            if not os.path.exists(p) or p in self.paths:
                continue
            try:
                cm = _cmap_of(p)
                # 只凭“能不能提供这些常用符号”来判断值不值得加
                if sum(1 for c in "∀∃⇒⇔⊆¬∂∇∅" if ord(c) in cm) < 5:
                    continue
                self.paths.append(p)
                self.cmaps.append(cm)
                self.ref.append(self.get(len(self.paths) - 1, REF_SIZE))
                self.sym_idx = len(self.paths) - 1
                return
            except Exception:
                continue

    def _has_outline(self, i: int, ch: str) -> bool:
        """该字体里 ch 是否真的有笔画（不是只有 cmap 条目的空字形）"""
        key = (i, ch)
        got = _OUTLINE_CACHE.get(key)
        if got is not None:
            return got
        try:
            bb = self.ref[i].getbbox(ch)
            h = (bb[3] - bb[1]) if bb else 0
            # 只看高度：空字形的 bbox 是 (0, baseline, em, baseline)，宽很大但高为 0
            ok = h > max(4, REF_SIZE * 0.04)
        except Exception:
            ok = False
        _OUTLINE_CACHE[key] = ok
        return ok

    def index_of(self, ch: str) -> int:
        if self.force is not None:
            return self.force
        if ch in BIGMATH and self.math_idx >= 0 and ord(ch) in self.cmaps[self.math_idx]:
            # 大符号（∫∑√∞…）走 math-font，但要求它确实有这个字形且有轮廓
            if self._has_outline(self.math_idx, ch):
                return self.math_idx
        o = ord(ch)
        if ch in GREEK_CHARS:
            gi = self.index_of_font(GREEK_FONT_NAME)
            if o in self.cmaps[gi] and self._has_outline(gi, ch):
                return gi
        # 按顺序找：优先“有 cmap 且有轮廓”的字体。
        # 只看 cmap 的话，会选中只有条目没笔画的神奇字体，符号直接消失。
        first = -1
        for i, cm in enumerate(self.cmaps):
            if i == self.sym_idx:
                continue
            if o in cm:
                if self._has_outline(i, ch):
                    return i
                if first < 0:
                    first = i
        # 手写体都没有：退到系统符号字体
        if self.sym_idx >= 0 and o in self.cmaps[self.sym_idx]:
            return self.sym_idx
        return first if first >= 0 else 0

    def set_math_font(self, path_or_name: str) -> bool:
        """指定数学符号字体（∫ ∑ √ 之类直接从它取）"""
        target = path_or_name
        if not os.path.exists(target):
            for f in HAND_FONT_FILES:
                if path_or_name.lower() in f.lower():
                    target = os.path.join(HAND_FONT_DIR, f)
                    break
        if not os.path.exists(target):
            return False
        if target in self.paths:
            self.math_idx = self.paths.index(target)
        else:
            self.paths.append(target)
            self.cmaps.append(_cmap_of(target))
            self.ref.append(self.get(len(self.paths) - 1, REF_SIZE))
            self.math_idx = len(self.paths) - 1
        self.cache = {}
        _BBOX.clear()
        return True

    def index_of_font(self, name: str) -> int:
        for i, p in enumerate(self.paths):
            if name in p:
                return i
        return 0

    def get(self, i: int, size_px: float) -> ImageFont.FreeTypeFont:
        key = (i, max(6, int(round(size_px))))
        f = self.cache.get(key)
        if f is None:
            f = ImageFont.truetype(self.paths[i], key[1])
            self.cache[key] = f
        return f

    def font_for(self, ch: str, size_px: float) -> ImageFont.FreeTypeFont:
        return self.get(self.index_of(ch), size_px)

    def advance_em(self, ch: str) -> float:
        try:
            return self.ref[self.index_of(ch)].getlength(ch) / REF_SIZE
        except Exception:
            return 1.0

    def bbox_of(self, ch: str):
        return self.ref[self.index_of(ch)].getbbox(ch)

    def ref_font(self, ch: str):
        return self.ref[self.index_of(ch)]

    def set_primary(self, name: str):
        """把某个字体当主字体（仍保留逐字回退）"""
        idx = next((i for i, p in enumerate(self.paths) if name in p), 0)
        # 系统符号字体固定在最后，不参与主字体重排
        keep = self.sym_idx
        movable = [i for i in range(len(self.paths)) if i != keep]
        order = [idx] + [i for i in movable if i != idx]
        if keep >= 0:
            order.append(keep)
        self.paths = [self.paths[i] for i in order]
        self.cmaps = [self.cmaps[i] for i in order]
        self.ref = [self.ref[i] for i in order]
        self.cache = {}
        _BBOX.clear()
        # 重排后重新定位兜底字体
        self.sym_idx = -1
        if keep >= 0:
            for i, p in enumerate(self.paths):
                if p.endswith(("seguisym.ttf", "cambria.ttc")):
                    self.sym_idx = i
                    break
        self.asc_em = self.ref[0].getmetrics()[0] / REF_SIZE
        self.desc_em = self.ref[0].getmetrics()[1] / REF_SIZE


def _cmap_of(path):
    try:
        from fontTools.ttLib import TTFont
        f = TTFont(path, lazy=True, fontNumber=0)
        cm = set()
        for t in f["cmap"].tables:
            cm |= set(t.cmap.keys())
        f.close()
        return cm
    except Exception:
        return set()


FB = FontBook()

# True = 公式整段锁死在 math-font（旧行为，会显得像印刷体贴上去）
# False = 公式字母/数字跟正文用同一套手写体，只有大符号走 math-font
FORCE_FORMULA_FONT = False

# ----------------------------------------------------------------------------
# Box：一段排好的内容
# ----------------------------------------------------------------------------
# ops:
#   ('g', ch, x, y, size)          —— 字形，x/y 为基线坐标系（em）
#   ('l', [(x0,y0),(x1,y1),...], w) —— 手绘线（em 坐标，w 为线宽 em）
#   ('b', box, dx, dy)             —— 子盒


@dataclass
class Box:
    w: float = 0.0
    asc: float = 0.0   # 基线以上高度
    desc: float = 0.0  # 基线以下深度
    ops: list = field(default_factory=list)

    def shift(self, dx: float, dy: float) -> "Box":
        out = []
        for op in self.ops:
            if op[0] == "g":
                out.append(("g", op[1], op[2] + dx, op[3] + dy, op[4]))
            elif op[0] == "l":
                out.append(("l", [(x + dx, y + dy) for x, y in op[1]], op[2]))
            else:
                out.append(("b", op[1], op[2] + dx, op[3] + dy))
        return Box(self.w, self.asc, self.desc, out)

    def scaled(self, k: float) -> "Box":
        out = []
        for op in self.ops:
            if op[0] == "g":
                out.append(("g", op[1], op[2] * k, op[3] * k, op[4] * k))
            elif op[0] == "l":
                out.append(("l", [(x * k, y * k) for x, y in op[1]], op[2] * k))
            else:
                out.append(("b", op[1], op[2] * k, op[3] * k))
        return Box(self.w * k, self.asc * k, self.desc * k, out)


def hbox(boxes: List[Box], gap: float = 0.0) -> Box:
    x = 0.0
    asc = desc = 0.0
    ops = []
    for b in boxes:
        ops.append(("b", b, x, 0.0))
        x += b.w + gap
        asc = max(asc, b.asc)
        desc = max(desc, b.desc)
    return Box(x - gap if boxes else 0.0, asc, desc, ops)


def vbox_center(boxes: List[Box], gap: float = 0.05) -> Box:
    """竖直堆叠，水平居中于 axis"""
    total = sum(b.asc + b.desc for b in boxes) + gap * (len(boxes) - 1)
    top = total / 2.0
    w = max(b.w for b in boxes)
    ops, y = [], -top
    for b in boxes:
        dy = y + b.asc
        ops.append(("b", b, (w - b.w) / 2.0, dy))
        y += b.asc + b.desc + gap
    return Box(w, total / 2.0, total / 2.0, ops)


# ----------------------------------------------------------------------------
# 手绘线
# ----------------------------------------------------------------------------

def hand_line(p0, p1, width=0.035, wobble=0.012, segs=0):
    x0, y0 = p0
    x1, y1 = p1
    d = math.hypot(x1 - x0, y1 - y0)
    if segs <= 0:
        segs = max(3, int(d / 0.18))
    pts = []
    nx, ny = (-(y1 - y0) / d if d else 0.0, (x1 - x0) / d if d else 0.0)
    for i in range(segs + 1):
        t = i / segs
        bow = math.sin(t * math.pi) * wobble * 0.45
        off = bow + random.gauss(0, wobble * 0.55)
        pts.append((x0 + (x1 - x0) * t + nx * off, y0 + (y1 - y0) * t + ny * off))
    w = width * random.uniform(0.85, 1.15)
    return Box(d, 0.0, 0.0, [("l", pts, w)])


# ----------------------------------------------------------------------------
# 手绘笔画算子（积分号/求和号/根号…自己画，不用字体放大）
# ----------------------------------------------------------------------------

def stroke_line(p0, p1, w0, w1, segs=0, jitter=0.018):
    """带笔锋的笔画：两头细中间粗，加点弧度"""
    x0, y0 = p0
    x1, y1 = p1
    d = math.hypot(x1 - x0, y1 - y0) or 1e-6
    if segs <= 0:
        segs = max(4, int(d / 0.18))
    nx, ny = (-(y1 - y0) / d, (x1 - x0) / d)
    bow = random.uniform(-0.35, 0.35) * jitter * d
    pieces = []
    pts = []
    for i in range(segs + 1):
        t = i / segs
        off = bow * math.sin(t * math.pi) + random.gauss(0, jitter * d * 0.35)
        pts.append((x0 + (x1 - x0) * t + nx * off,
                    y0 + (y1 - y0) * t + ny * off))
    for i in range(segs):
        t0, t1 = i / segs, (i + 1) / segs
        tr0, tr1 = t0 ** 0.65, t1 ** 0.65
        w_a = w0 + (w1 - w0) * tr0
        w_b = w0 + (w1 - w0) * tr1
        pieces.append(("l", [pts[i], pts[i + 1]], max(0.012, (w_a + w_b) / 2)))
    box = Box(d, max(y0, y1, 0) - min(y0, y1, 0), 0.0, pieces)
    box.asc = -min(y0, y1)
    box.desc = max(y0, y1)
    return box


def stroke_integral(size=1.0, o=False):
    """手写积分号：上端一个弯勾，一笔甩下来到底部翘尾

    只画**一个** ∫。∬ / ∭ 不在这里拼，改由 bigop 分支把 N 个
    完全相同的 ∫ 并排（每个都是同一个 Box，形状一模一样）。
    """
    h = 1.12 * size
    ops = []
    span = 0.36 * size
    dx = 0.0
    pts = [
        (0.16 + dx, -h * 0.97),
        (0.04 + dx, -h * 0.70),
        (0.00 + dx, -h * 0.15),
        (0.10 + dx, h * 0.55),
        (0.20 + dx, h * 0.90),
        (0.26 + dx, h * 0.97),
    ]
    # 上端往右勾
    pts[0] = (0.20 + dx, -h * 1.00)
    pts.insert(0, (0.34 + dx, -h * 0.90))
    thick = 0.075 * size
    for i in range(len(pts) - 1):
        p0, p1 = pts[i], pts[i + 1]
        t = i / (len(pts) - 1)
        w = thick * (0.45 + 1.1 * math.sin(math.pi * (0.12 + 0.8 * t)))
        ops.append(stroke_line(p0, p1, w, w, jitter=0.010))
    if o:
        # 积分号中间一个小圆（闭合积分）
        cx, cy, r = 0.16 * size, 0.06 * size, 0.135 * size
        segs = 12
        cpts = []
        for i in range(segs + 1):
            a = 2 * math.pi * i / segs + 0.3
            cpts.append((cx + r * 1.05 * math.cos(a), cy + r * math.sin(a)))
        for i in range(segs):
            ops.append(("l", [cpts[i], cpts[i + 1]], 0.030 * size))
    return Box(span + 0.04 * size, h, h * 0.05, ops)


def stroke_sum(size=1.0, prod=False):
    """手写 Σ / Π：上下两横粗，中间斜线一笔连"""
    h = 1.18 * size
    w = 0.72 * size
    ops = []
    th = 0.085 * size
    if prod:
        top = stroke_line((0.02, -h / 2), (w - 0.02, -h / 2), th * 0.8, th * 0.8, jitter=0.006)
        bot = stroke_line((0.02, h / 2), (w - 0.02, h / 2), th * 0.8, th * 0.8, jitter=0.006)
        ops += [top.ops, bot.ops]
        for dx in (0.16, w / 2, w - 0.16):
            ops.append(stroke_line((dx, -h / 2), (dx, h / 2), th, th * 1.15).ops)
        return Box(w + 0.08 * size, h / 2, h / 2, [o for sub in ops for o in sub])
    top = stroke_line((0.04, -h * 0.52), (w, -h * 0.50), th * 1.15, th * 0.7, jitter=0.008)
    mid1 = stroke_line((w, -h * 0.50), (0.12, h * 0.49), th * 0.8, th * 1.0, jitter=0.008)
    bot = stroke_line((0.04, h * 0.50), (w, h * 0.52), th * 1.15, th * 0.7, jitter=0.008)
    for b in (top, mid1, bot):
        ops += b.ops
    return Box(w + 0.10 * size, h * 0.62, h * 0.58, ops)


def stroke_polyline(corners, widths, jitter=0.007):
    """一笔画完的折线：各顶点只抖一次，相邻段共用端点，转角不断开。
    corners: 折点列表；widths: 每段的笔宽（与段数等长）"""
    pts = []
    for i in range(len(corners) - 1):
        (x0, y0), (x1, y1) = corners[i], corners[i + 1]
        d = math.hypot(x1 - x0, y1 - y0) or 1e-6
        nx, ny = (-(y1 - y0) / d, (x1 - x0) / d)
        n = max(3, int(d / 0.12))
        bow = random.uniform(-0.3, 0.3) * jitter * d
        for k in range(n):
            t = k / n
            off = bow * math.sin(t * math.pi) + random.gauss(0, jitter * d * 0.3)
            pts.append((x0 + (x1 - x0) * t + nx * off, y0 + (y1 - y0) * t + ny * off))
    pts.append(corners[-1])
    ops = []
    for i in range(len(pts) - 1):
        seg = i / (len(pts) - 1)
        seg_i = min(len(widths) - 1, int(seg * len(widths)))
        ops.append(("l", [pts[i], pts[i + 1]], widths[seg_i]))
    ys = [p[1] for p in pts]
    xs = [p[0] for p in pts]
    return Box(max(xs) - min(xs), -min(ys), max(ys), ops)


def stroke_sqrt_hook(box_w, filled_to, asc, desc, size=1.0, x0=0.0, apex_x=None):
    """手写根号：短勾 + 左下斜 + 右上斜长 + 顶部横线，一气写完。
    x0 = 短勾起点（前面留给根指数的宽度）；apex_x = 斜线顶点，应等于正文起点"""
    top = -(asc + 0.05 * size)
    bot = 0.10 * size
    if apex_x is None:
        apex_x = 0.40 * size
    corners = [(x0 + 0.02 * size, -0.12 * size),
               (x0 + apex_x * 0.32, bot),
               (apex_x, top),
               (max(filled_to, apex_x + 0.05 * size), top)]
    th = 0.050 * size
    widths = [th * 1.45, th * 1.1, th * 0.85]
    box = stroke_polyline(corners, widths, jitter=0.007)
    box.asc = asc + 0.05 * size
    box.desc = 0.10 * size
    box.w = filled_to
    return box




def stroke_frac_bar(w, size=1.0):
    th = 0.036 * size
    b = stroke_line((0.0, 0.0), (w, 0.0), th * 1.2, th * 0.9, jitter=0.004)
    b.asc, b.desc = 0.02 * size, 0.02 * size
    return b


GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε",
    "varepsilon": "ε", "zeta": "ζ", "eta": "η", "theta": "θ", "iota": "ι",
    "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π",
    "rho": "ρ", "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ",
    "varphi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ",
    "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
}

SYMBOL = {
    "times": "×", "div": "÷", "pm": "±", "mp": "∓", "cdot": "·", "ast": "*",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ne": "≠", "neq": "≠",
    "approx": "≈", "equiv": "≡", "sim": "∼", "propto": "∝", "infty": "∞",
    "to": "→", "rightarrow": "→", "leftarrow": "←", "Rightarrow": "⇒",
    "Leftarrow": "⇐", "leftrightarrow": "↔", "implies": "⇒", "iff": "⇔",
    "in": "∈", "notin": "∉", "subset": "⊂", "subseteq": "⊆", "cup": "∪",
    "cap": "∩", "emptyset": "∅", "forall": "∀", "exists": "∃",
    "angle": "∠", "perp": "⊥", "parallel": "∥", "circ": "°",
    "cdots": "⋯", "ldots": "…", "dots": "…", "vdots": "⋮",
    "therefore": "∴", "because": "∵", "prime": "′",
    "partial": "∂", "nabla": "∇", "prime2": "″",
    "triangle": "△", "square": "□", "neg": "¬", "land": "∧", "lor": "∨",
    "pm ": "±", "hbar": "ℏ", "ell": "ℓ", "Re": "ℜ", "Im": "ℑ",
    # ---- 补漏：这批在四支手写字体里都没有字形，会走 seguisym 兜底。
    # 有总比静默消失强；想要手写风得换字体或手绘笔画。
    "setminus": "∖", "smallsetminus": "∖",
    "varnothing": "∅",
    "Leftrightarrow": "⇔",
    "cong": "≅",
    "mapsto": "↦",
    "lfloor": "⌊", "rfloor": "⌋", "lceil": "⌈", "rceil": "⌉",
    # 这两个云烟/李国夫/义启里有字形，能走手写体
    "uparrow": "↑", "downarrow": "↓",
}

BIGOP = {
    "sum": "∑", "prod": "∏", "int": "\u222b", "iint": "\u222b\u222b", "iiint": "\u222b\u222b\u222b",
    "oint": "∮",
    "bigcup": "⋃", "bigcap": "⋂", "coprod": "∐",
}

SPACES = {
    ",": 0.17, ":": 0.22, ";": 0.28, "quad": 1.0, "qquad": 2.0, " ": 0.33,
    "!": -0.17,
}

FUNCNAME = {
    "sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos", "arctan",
    "sinh", "cosh", "tanh", "log", "ln", "lg", "exp", "lim", "max", "min",
    "sup", "inf", "det", "gcd", "lcm", "deg", "dim", "ker", "arg",
}

# 可伸缩括号：用 4 档缩放（够手写笔记用）
DELIM = {"(": "(", ")": ")", "[": "[", "]": "]", "{": "{", "}": "}",
         "|": "|", "\\{": "{", "\\}": "}", ".": ""}


def _bbox(ch: str):
    gi = FB.index_of(ch)
    key = (ch, gi)
    b = _BBOX.get(key)
    if b is None:
        b = FB.ref_font(ch).getbbox(ch)
        _BBOX[key] = b
    return b


def glyph_box(ch: str, size: float = 1.0) -> Box:
    """按字形真实边界定 asc/desc —— 否则小写字母会带一大截空白，
    分数/上下标/分数线就全偏。"""
    if ch == " ":
        return Box(0.33 * size, 0.0, 0.0, [])
    w = FB.advance_em(ch) * size
    b = _bbox(ch)
    asc_px = FB.asc_em * REF_SIZE
    asc = max(0.0, asc_px - b[1]) / REF_SIZE * size
    desc = max(0.0, b[3] - asc_px) / REF_SIZE * size
    return Box(w, asc, desc, [("g", ch, 0.0, 0.0, size)])


_BBOX = {}

# ----------------------------------------------------------------------------
# 公式用的字形盒：手写体的拉丁字母/数字/运算符普遍「瘦」（云烟体 x 只有 0.35em），
# 直接用会把分式、上下标挤成一团。这里给每类字符一个最小步进下限，
# 字形在更宽的盒子里居中，手写笔记的疏松感就出来了。
# ----------------------------------------------------------------------------

MATH_MIN_ADV = {
    "alnum": 0.52,
    "op": 0.46,      # + − = < > ± × ÷
    "delim": 0.32,   # ( ) [ ] { } |
    "punct": 0.26,   # . , : ;
}


def _adv_class(ch: str) -> str:
    if ch.isalnum() or ch in "αβγδεζηθικλμνξπρστυφχψωΓΔΘΛΞΠΣΦΨΩ":
        return "alnum"
    if ch in "+-=<>±∓×÷≤≥≠≈≡∈∪∩→⇒":
        return "op"
    if ch in "()[]{}|":
        return "delim"
    return "punct"


def math_glyph_box(ch: str, size: float = 1.0, floor_k: float = 1.0) -> Box:
    """公式字形：真实 bbox 定 asc/desc，再套一个最小步进下限。
    floor_k < 1 用于 sin/cos/lim 这类函数名——它们在手稿里是连写的，不能摊开。"""
    b = glyph_box(ch, size)
    floor = MATH_MIN_ADV[_adv_class(ch)] * size * floor_k
    if b.w >= floor or not b.ops:
        return b
    g = b.ops[0]
    dx = (floor - b.w) / 2.0
    return Box(floor, b.asc, b.desc, [("g", g[1], g[2] + dx, g[3], g[4])])
def visual_box(ch: str, size: float = 1.0) -> Box:
    return math_glyph_box(ch, size)


# ----------------------------------------------------------------------------
# 解析
# ----------------------------------------------------------------------------

def tokenize(s: str):
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c == "\\":
            j = i + 1
            if j < n and s[j].isalpha():
                while j < n and s[j].isalpha():
                    j += 1
                out.append(("cmd", s[i + 1:j]))
                i = j
            elif j < n:
                out.append(("cmd", s[j]))
                i = j + 1
            else:
                i += 1
        elif c in "{}^_&":
            out.append((c, c))
            i += 1
        elif c == "~":
            out.append(("ch", " "))
            i += 1
        elif c.isspace():
            out.append(("sp", " "))
            i += 1
        else:
            out.append(("ch", c))
            i += 1
    return out


class Parser:
    def __init__(self, toks):
        self.t = toks
        self.i = 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def next(self):
        tok = self.peek()
        self.i += 1
        return tok

    def _delim_char(self, kind, val, default):
        r"""\left / \right 后面的东西转成单个字符。
        以前直接把 v 当字符用，\left\lfloor 会拿到 'lfloor' 六个字母，
        后面 ord(ch) 当场 TypeError 崩掉。"""
        if kind == "ch":
            return val if val else default
        if kind == "cmd":
            if val in ("{", "}", "|"):
                return val
            if val == ".":
                return ""          # \left. 表示不画
            mapped = SYMBOL.get(val) or GREEK.get(val) or BIGOP.get(val)
            if mapped:
                return mapped
            return default
        return default

    def parse_seq(self, stop=("}", "&")) -> list:
        nodes = []
        while True:
            k, v = self.peek()
            if k is None or (k == "cmd" and v in ("right", "end")) or k in stop:
                break
            if k == "sp":
                self.next()
                continue
            node = self.parse_atom()
            if node is None:
                break
            sc = self.parse_scripts(node)
            nodes.append(sc[0] if sc else node)
        return nodes

    def parse_group(self):
        # 跳过空格：\sqrt 2、\frac 1 2 这种不带花括号的写法，
        # 空格不跳的话会被 parse_atom 当成空字符吞掉，参数变成空，
        # 后面的 2 就跑到根号外面去了。
        while self.peek()[0] == "sp":
            self.next()
        k, v = self.peek()
        if k == "{":
            self.next()
            nodes = self.parse_seq()
            if self.peek()[0] == "}":
                self.next()
            return nodes
        node = self.parse_atom()
        return [node] if node else []

    def parse_arg(self) -> list:
        return self.parse_group()

    def parse_atom(self):
        k, v = self.next()
        if k is None:
            return None
        if k == "{":
            nodes = self.parse_seq()
            if self.peek()[0] == "}":
                self.next()
            return ("group", nodes)
        if k == "ch":
            return ("ch", v)
        if k == "cmd":
            return self.parse_cmd(v)
        if k == "&":
            return ("ch", " ")
        return ("ch", "")

    def parse_scripts(self, base):
        subs, sups = [], []
        while True:
            k, _ = self.peek()
            if k == "^":
                self.next()
                sups.append(self.parse_arg())
            elif k == "_":
                self.next()
                subs.append(self.parse_arg())
            else:
                break
        if not subs and not sups:
            return []
        return [("base", base, subs, sups)]

    def parse_cmd(self, name: str):
        if name == "frac" or name == "dfrac" or name == "tfrac":
            a = self.parse_arg()
            b = self.parse_arg()
            return ("frac", a, b)
        if name == "sqrt":
            idx = None
            if self.peek()[0] == "ch" and self.peek()[1] == "[":
                self.next()
                idx = self.parse_seq(stop=("]",))
                if self.peek()[0] == "ch" and self.peek()[1] == "]":
                    self.next()
            return ("sqrt", idx, self.parse_arg())
        if name in BIGOP:
            return ("bigop", BIGOP[name])
        if name in GREEK:
            return ("ch", GREEK[name])
        if name in SYMBOL:
            return ("ch", SYMBOL[name])
        if name in SPACES:
            return ("space", SPACES[name])
        if name in ("lim", "max", "min", "sup", "inf", "det", "gcd", "lcm"):
            return ("limop", name)
        if name in FUNCNAME:
            return ("text", name, "roman")
        if name == "text" or name == "mathrm" or name == "operatorname":
            nodes = self.parse_arg()
            return ("textgroup", nodes, "roman")
        if name == "mathbf" or name == "boldsymbol" or name == "vec" or name == "overline":
            return ("group", self.parse_arg())
        if name == "left":
            k, v = self.next()
            open_ch = self._delim_char(k, v, "(")
            nodes = self.parse_seq()
            close_ch = ""
            if self.peek()[0] == "cmd" and self.peek()[1] == "right":
                self.next()
                k2, v2 = self.next()
                close_ch = self._delim_char(k2, v2, ")")
            return ("delim", open_ch, nodes, close_ch)
        if name in ("begin", "end"):
            self.parse_arg()
            return ("ch", "")
        if name == "\\":
            return ("ch", " ")
        return ("ch", "")


# ----------------------------------------------------------------------------
# 布局
# ----------------------------------------------------------------------------

AXIS = 0.26      # 数学轴高度（em）—— 分数线的位置
THIN = 0.032     # 分数线粗细
SCRIPT = 0.62    # 上下标缩放


def layout(nodes: list, size: float = 1.0) -> Box:
    return hbox([layout_node(n, size) for n in nodes if n is not None]) if nodes else Box()


def layout_node(n, size=1.0) -> Box:
    kind = n[0]

    if kind == "ch":
        ch = n[1]
        if not ch:
            return Box()
        if ch in "+-=<>±∓≤≥≠≈≡→⇒∈∪∩":
            g = math_glyph_box(ch, size)
            sp = 0.07 * size
            return Box(g.w + sp * 2, g.asc, g.desc,
                       [("b", g.shift(sp, 0), 0, 0)])
        return math_glyph_box(ch, size * (0.97 if ch.isalnum() else 1.0))

    if kind == "space":
        return Box(n[1] * size, 0.0, 0.0, [])

    if kind == "group":
        return layout(n[1], size)

    if kind == "textgroup":
        b = layout(n[1], size)
        return b
    if kind == "text":
        # 函数名（sin/lim/...）：正体，略窄；连写不摊开
        s = n[1]
        return hbox([math_glyph_box(c, size * 0.92, floor_k=0.62) for c in s])

    if kind == "frac":
        # 上下限处的分数很容易长到顶上一行，分子分母都再缩一点、贴紧一点
        # 已经在上下标层级（size 较小）时再降一档，不然一个分数能占两行高
        fs = 0.74 if size >= 0.85 else 0.62
        num = layout(n[1], size * fs)
        den = layout(n[2], size * fs)
        gap = (0.15 if size >= 0.85 else 0.10) * size
        shift_up = 0.02 * size
        shift_dn = 0.16 * size
        num_y = -(AXIS + gap + num.desc) + shift_up
        den_y = AXIS + gap + den.asc - shift_dn * 0.55
        w = max(num.w, den.w) + 0.44 * size
        # num_y 里已经含了 AXIS（分数线到轴的距离），shift 不能再减一次，
        # 否则分子会被多抬 0.26em，看着和分数线完全脱开。
        num = num.shift((w - num.w) / 2, num_y)
        den = den.shift((w - den.w) / 2, den_y)
        bar = stroke_frac_bar(w + 0.14 * size, size).shift(-0.07 * size, -AXIS)
        asc = max(-num_y + num.asc, AXIS + 0.08 * size)
        desc = max(den_y + den.desc, 0.02 * size)
        return Box(w, asc, desc, [("b", num, 0, 0), ("b", den, 0, 0), ("b", bar, 0, 0)])

    if kind == "sqrt":
        idx, body = n[1], n[2]
        b = layout(body, size * 0.97)
        top = -(b.asc + 0.16 * size)
        bot = 0.10 * size
        idx_w = 0.0
        ops = []
        if idx:
            ib = layout(idx, size * 0.5)
            idx_w = max(ib.w, 0.18 * size) + 0.04 * size
            ops.append(("b", ib, 0.0, top + 0.06 * size + ib.desc))
        hw = idx_w + 0.52 * size
        pad = 0.16 * size
        w = hw + b.w + pad
        # 斜线顶点与正文起点 hw 共用同一个值，否则横线和被开方内容之间会露缝
        hook = stroke_sqrt_hook(w, w, b.asc + 0.16 * size, max(b.desc, 0.10 * size),
                                size, x0=idx_w, apex_x=hw)
        ops.append(("b", hook, 0, 0))
        ops.append(("b", b.shift(hw, 0.0), 0, 0))
        asc = b.asc + 0.16 * size
        desc = max(b.desc, 0.10 * size)
        if idx:
            ib = layout(idx, size * 0.5)
            ops.append(("b", ib, 0.02 * size, top + 0.02 * size + ib.desc))
        return Box(w, asc, desc, ops)

    if kind == "limop":
        s = n[1]
        return hbox([math_glyph_box(c, size * 0.95, floor_k=0.62) for c in s])

    if kind == "bigop":
        ch = n[1]
        # ∬ / ∭ 映射成 "∫∫" / "∫∫∫"（多个 U+222B）：
        # 走字体，一个个取 ∫ 的字形并排，跟单个 ∫ 长得一模一样。
        # 字体里 ∫ 的字形只有 0.23em 宽，盒子却有 1.45em（大量留白），
        # 直接并排会拉得很开 → 用负 gap 把留白吃回去，让两笔靠在一起。
        if len(ch) > 1 and set(ch) == {"∫"}:
            one = visual_box("∫", size * 1.45)
            return hbox([one] * len(ch), gap=-1.15 * size)
        if HAND_STROKES:
            if ch in "∫∮":
                return stroke_integral(size, o=(ch == "∮"))
            if ch == "∑":
                return stroke_sum(size)
            if ch in "∏∐":
                return stroke_sum(size, prod=True)
        s = 1.55 if ch in "∑∏∐" else 1.45
        return visual_box(ch, size * s)

    if kind == "delim":
        open_ch, nodes, close_ch = n[1], n[2], n[3]
        body = layout(nodes, size)
        need_h = body.asc + body.desc
        body_mid = (body.desc - body.asc) / 2.0   # 基线坐标系里的竖直中心（向下为正）

        def _delim(ch):
            if ch in (".", "", None):
                return None
            scale = max(1.0, min(1.35, need_h / (0.86 * size)))
            d = visual_box(DELIM.get(ch, ch), size * scale)
            # 放大后的括号按中心对齐，否则只会坐在基线上、上下都没居中
            return d.shift(0.0, body_mid - (d.desc - d.asc) / 2.0)

        parts = [p for p in (_delim(open_ch), body, _delim(close_ch)) if p is not None]
        return hbox(parts)

    if kind == "base":
        base, subs, sups = n[1], n[2], n[3]
        b = layout_node(base, size)
        big = base[0] in ("bigop", "limop")
        # integral 现在可能是 "∫" / "∫∫" / "∫∫∫"，统一按"含 ∫"判断
        integral = big and "∫" in base[1]
        sub_s = size * SCRIPT
        sup_s = size * SCRIPT
        sup_b = layout(sups[0], sup_s) if sups else None
        sub_b = layout(subs[0], sub_s) if subs else None

        if big and (sup_b or sub_b) and not integral:
            sup_b = sup_b.shift((b.w - sup_b.w) / 2, -b.asc - sup_b.desc - 0.04 * size) if sup_b else None
            sub_b = sub_b.shift((b.w - sub_b.w) / 2, b.desc + sub_b.asc + 0.04 * size) if sub_b else None
            ops = [("b", b, 0, 0)]
            asc, desc, w = b.asc, b.desc, b.w
            if sup_b:
                ops.append(("b", sup_b, 0, 0))
                asc = b.asc + sup_b.asc + sup_b.desc + 0.04 * size
            if sub_b:
                ops.append(("b", sub_b, 0, 0))
                desc = b.desc + sub_b.asc + sub_b.desc + 0.04 * size
            return Box(w, asc, desc, ops)

        w = b.w
        asc, desc = b.asc, b.desc
        ops = [("b", b, 0, 0)]
        # 积分上下限的位置：单个 ∫ / ∮ 挂在自己右边；
        # "∫∫" / "∫∫∫" 是多个 ∫ 并排的盒子，下标要跑到**最后一个** ∫
        # 底下，否则就叠在中间那几个号身上了。
        n_int = base[1].count("∫") if "∫" in base[1] else 0
        if n_int >= 2:
            one_w = b.w / n_int
            dx0 = b.w - one_w * 0.55
        else:
            dx0 = b.w - 0.05 * size
        if integral and (sup_b or sub_b):
            # 积分上下限：上限抬高、下限压低，两者竖直方向错开，不叠在一起
            x_lim = dx0 + 0.02 * size
            if sup_b:
                sup_b = sup_b.shift(x_lim, -b.asc * 0.55 - sup_b.desc)
                ops.append(("b", sup_b, 0, 0))
                w = max(w, x_lim + sup_b.w)
                asc = max(asc, b.asc * 0.55 + sup_b.asc + sup_b.desc)
            if sub_b:
                sub_b = sub_b.shift(x_lim, b.desc * 0.45 + sub_b.asc)
                ops.append(("b", sub_b, 0, 0))
                w = max(w, x_lim + sub_b.w)
                desc = max(desc, b.desc * 0.45 + sub_b.asc + sub_b.desc)
            return Box(w, asc, desc, ops)
        if sup_b:
            sup_b = sup_b.shift(dx0, -0.50 * size - sup_b.desc * 0.2)
            ops.append(("b", sup_b, 0, 0))
            w = max(w, dx0 + sup_b.w)
            asc = max(asc, 0.50 * size + sup_b.asc + sup_b.desc)
        if sub_b:
            sub_b = sub_b.shift(dx0, 0.26 * size + sub_b.asc * 0.3)
            ops.append(("b", sub_b, 0, 0))
            w = max(w, dx0 + sub_b.w)
            desc = max(desc, 0.26 * size + sub_b.asc + sub_b.desc)
        return Box(w, asc, desc, ops)

    return Box()


# ----------------------------------------------------------------------------
# 渲染
# ----------------------------------------------------------------------------

def draw_box(page: Image.Image, box: Box, x: float, y: float, size_px: float,
             color=(40, 36, 33), ink_var=0.10, rng: random.Random = None,
             angle_sigma: float = 3.0):
    """x,y = 盒子原点（基线左端）的页面像素坐标"""
    rng = rng or random
    for op in box.ops:
        if isinstance(op, Box):
            # 方便直接用返回的 Box 拼内容
            draw_box(page, op, x, y, size_px, color, ink_var, rng, angle_sigma)
            continue
        if op[0] == "g":
            _, ch, gx, gy, gs = op
            px = x + gx * size_px
            py = y + gy * size_px
            paint_glyph(page, ch, gs * size_px, px, py, color, rng, ink_var, angle_sigma)
        elif op[0] == "l":
            _, pts, w = op
            pp = [(x + a * size_px, y + b * size_px) for a, b in pts]
            d = ImageDraw.Draw(page)
            d.line(pp, fill=color, width=max(1, int(round(w * size_px))), joint="curve")
        else:
            _, sub, dx, dy = op
            draw_box(page, sub, x + dx * size_px, y + dy * size_px, size_px, color,
                     ink_var, rng, angle_sigma)


_GLYPH_CACHE = {}


def paint_glyph(page, ch, size_px, x, y, color, rng, ink_var, angle_sigma=3.0):
    """在 (x=左端, y=基线) 处画一个带随机旋转的字"""
    size_int = max(6, int(round(size_px)))
    gi = FB.index_of(ch)
    font = FB.get(gi, size_int)
    key = (ch, size_int, gi)
    cached = _GLYPH_CACHE.get(key)
    if cached is None:
        asc_px, desc_px = font.getmetrics()
        bbox = font.getbbox(ch)
        left = bbox[0]
        pad_x = 8
        pad_y = 6
        w = max(1, int(bbox[2] - bbox[0]) + pad_x * 2)
        h = max(1, int(asc_px + desc_px) + pad_y * 2)
        tmp = Image.new("L", (w, h), 0)
        # anchor 'la' = (left, ascender) → ascender 放在 pad_y 处
        ImageDraw.Draw(tmp).text((pad_x - left, pad_y), ch, font=font, fill=255)
        cached = (tmp, pad_y + asc_px, pad_x)   # 基线与顶的距离, 左边界内缩
        _GLYPH_CACHE[key] = cached
    tmp, base_off, pad_x = cached

    ang = rng.gauss(0, angle_sigma)  # 度
    rot = tmp.rotate(ang, resample=Image.BICUBIC, expand=True,
                     center=(tmp.width / 2, tmp.height / 2))
    cx = x - pad_x + tmp.width / 2
    cy = y - base_off + tmp.height / 2
    px = int(round(cx - rot.width / 2))
    py = int(round(cy - rot.height / 2))

    a = 1.0 + rng.uniform(-ink_var, ink_var * 0.5)
    if a < 0.92:
        rot = rot.point(lambda v: int(v * a))
    page.paste(color, (px, py), rot)


# ----------------------------------------------------------------------------
# 一行内容 = 若干 item（可断点）
# ----------------------------------------------------------------------------

@dataclass
class Item:
    box: Box
    kind: str  # 'char' | 'math' | 'space'
    text: str = ""


def text_items(s: str, size: float) -> List[Item]:
    return [Item(glyph_box(c, size), "char", c) for c in s]


def build_paragraph_items(text: str, size: float, math_font: str = None,
                          word_spacing: float = 0.0, ws_sigma: float = 0.0) -> List[Item]:
    """把含 $...$ / $$...$$ 的文本拆成 item 流；math_font 指定公式字体名"""
    items: List[Item] = []
    mi = FB.index_of_font(math_font) if (math_font and FORCE_FORMULA_FONT) else None
    i, n = 0, len(text)
    while i < n:
        if text.startswith("$$", i):
            j = text.find("$$", i + 2)
            if j < 0:
                j = n
            src = text[i + 2:j]
            FB.force = mi
            nodes = Parser(tokenize(src)).parse_seq()
            box = layout(nodes, size)
            FB.force = None
            items.append(Item(box, "math", src))
            i = j + 2
        elif text[i] == "$":
            j = text.find("$", i + 1)
            if j < 0:
                j = n
            src = text[i + 1:j]
            FB.force = mi
            nodes = Parser(tokenize(src)).parse_seq()
            box = layout(nodes, size * 0.995)
            FB.force = None
            items.append(Item(box, "math", src))
            i = j + 1
        else:
            sp = word_spacing + (random.gauss(0, ws_sigma) if ws_sigma else 0.0)
            items.append(Item(char_box(text[i], size, sp), "char", text[i]))
            i += 1
    return items


NOK_START = "，。、；：？！）》」』】…·"
NOK_END = "（《「『【"


def char_box(ch: str, size: float, word_spacing: float = 0.0) -> Box:
    """汉字/标点的水平步进。云烟等字体里汉字宽度只有 0.5em（字形会溢出），
    这里给汉字补到 ~1em，全角标点按 0.42em 算，避免字挤成一团。"""
    o = ord(ch)
    w = FB.advance_em(ch) * size
    if 0x4E00 <= o <= 0x9FFF or ch in "　":
        if w < 0.92 * size:
            w = 0.92 * size
    elif ch in "，。、；：？！（）《》【】「」『』…—" or ch == " ":
        w = 0.42 * size if ch != " " else 0.33 * size
    return Box(w + (word_spacing if ch != " " else 0.0), FB.asc_em * size, FB.desc_em * size,
               [("g", ch, 0.0, 0.0, size)])

if __name__ == "__main__":
    main = None
