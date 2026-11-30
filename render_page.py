# -*- coding: utf-8 -*-
"""render_page.py — 手写模拟器的观感 + LaTeX 公式排版 → 一张/多张图。

排版参数（字号/行距/边距/抖动）直接读原「手写模拟器 v2.2」的
Parameter\\背景N.json，所以出图和它在同一套默认格式上。

用法：
    from render_page import render, load_params
    render("笔记.txt", "out/page", params=load_params("1"))
"""
from __future__ import annotations

import json
import math
import os
import random
from typing import List, Optional, Tuple

from PIL import Image

from hwmath import (FB, FORCE_FORMULA_FONT, Box, Item, build_paragraph_items,
                    char_box, draw_box, paint_glyph, NOK_END, NOK_START)

from asset_paths import (BACKGROUNDS, DEFAULT_BG,  # noqa: F401
                         PARAM_DIR)

# 原程序的默认参数（Parameter\背景1.json）
DEFAULT_PARAMS = {
    "font_size": 100, "line_spacing": 143,
    "left_margin": 180, "top_margin": 140, "right_margin": 100, "bottom_margin": 70,
    "word_spacing": 5.0, "line_spacing_sigma": 0.0, "font_size_sigma": 2.0,
    "word_spacing_sigma": 2.0, "perturb_x_sigma": 3.0, "perturb_y_sigma": 3.0,
    "perturb_theta_sigma": 0.05,
}


def load_params(bg_key: str = "1") -> dict:
    """读原程序对应背景纸的参数文件"""
    p = os.path.join(PARAM_DIR, f"背景{bg_key}.json")
    data = dict(DEFAULT_PARAMS)
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            with open(p, "r", encoding=enc) as f:
                data.update(json.load(f))
            break
        except Exception:
            continue
    return data


def detect_hlines(bg_path: str, min_gap: int = 15) -> List[float]:
    """找出纸张上的横线 y 坐标（用来把字坐在线上）"""
    try:
        import numpy as np
    except Exception:
        return []
    im = Image.open(bg_path).convert("L")
    a = np.asarray(im, dtype=np.float32)
    H, W = a.shape
    c0, c1 = int(W * 0.2), int(W * 0.8)
    prof = a[:, c0:c1].mean(axis=1)
    prof = np.convolve(prof, np.ones(5) / 5, mode="same")
    d = 25
    hits = []
    for y in range(d, H - d):
        if prof[y] < prof[y - d] - 1.6 and prof[y] < prof[y + d] - 1.6:
            hits.append((y, float(prof[y])))
    merged = []
    for y, v in hits:
        if merged and y - merged[-1][0] <= min_gap:
            if v < merged[-1][1]:
                merged[-1] = (y, v)
        else:
            merged.append((y, v))
    ys = [float(y) for y, _ in merged]
    if len(ys) < 3:
        return []
    gaps = sorted(b - a2 for a2, b in zip(ys, ys[1:]))
    med = gaps[len(gaps) // 2]
    # 只留大致等距、间距在 60~400px 的“真线”
    keep = []
    for i, y in enumerate(ys):
        ok = False
        if i + 1 < len(ys) and abs((ys[i + 1] - y) - med) < med * 0.45:
            ok = True
        if i and abs((y - ys[i - 1]) - med) < med * 0.45:
            ok = True
        if ok and 60 <= med <= 400:
            keep.append(y)
    return keep


def break_lines(items: List[Item], maxw: float, indent: float) -> List[Tuple[list, float]]:
    lines = []
    cur, x, ind = [], indent, indent
    for it in items:
        w = it.box.w
        if x + w > maxw and cur:
            lines.append((cur, ind))
            cur, x, ind = [], 0.0, 0.0
        cur.append(it)
        x += w
    if cur:
        lines.append((cur, ind))
    out = []
    for l, li in lines:
        out.extend(fix_edges(l, li))
    return out


def fix_edges(items: List[Item], ind: float) -> List[Tuple[list, float]]:
    """断行处的避头尾：行首不能是标点，行尾不能是左括号/左引号"""
    cur = list(items)
    # 行首禁则：把首个标点退回上一行（由上一行尾部吸收，宽度超一点没关系）
    lead = []
    while len(cur) > 1 and cur[0].kind == "char" and cur[0].text in NOK_START:
        lead.append(cur.pop(0))
    # 行尾禁则：左括号之类不能留在行尾
    tail = []
    while len(cur) > 1 and cur[-1].kind == "char" and cur[-1].text in NOK_END:
        tail.insert(0, cur.pop())
    res = [(cur, ind)]
    if lead:
        res.insert(0, (lead, ind))
    if tail:
        res.append((tail, 0.0))
    return res



def layout_document(text: str, maxw_em: float, math_font: str = None,
                    word_spacing: float = 0.0, ws_sigma: float = 0.0):
    out = []
    for p in text.split("\n"):
        if not p.strip():
            out.append(([], 0.0, True))
            continue
        items = build_paragraph_items(p, 1.0, math_font, word_spacing, ws_sigma)
        plines = break_lines(items, maxw_em, 2.0)
        for items_line, ind in plines:
            out.append((items_line, ind, False))
        # 纯公式/短行（几乎没汉字）后面自动空一行，给上下限留地方
        if is_math_heavy_line(items) or len(plines) > 1:
            out.append(([], 0.0, True))
    return out


def is_math_heavy_line(items: List[Item]) -> bool:
    if not items:
        return False
    math_w = sum(it.box.w for it in items if it.kind == "math")
    total = sum(it.box.w for it in items) or 1.0
    cjk = sum(1 for it in items if it.kind == "char" and "\u4e00" <= it.text <= "\u9fff")
    return math_w / total > 0.45 and cjk <= 3


def render(text: str,
           out_prefix: str,
           bg_path: str = DEFAULT_BG,
           params: Optional[dict] = None,
           color=(40, 36, 33),
           seed: int = 2026,
           max_pages: int = 0,
           math_font: str = "李国夫",
           quality: int = 92,
           align_lines: bool = True,
           overwrite: bool = False,
           **overrides) -> List[str]:
    """params 里给的是原模拟器的像素参数；overrides 可覆盖单个字段"""
    P = dict(params or DEFAULT_PARAMS)
    P.update(overrides)

    rng = random.Random(seed)
    random.seed(seed)

    bg = Image.open(bg_path).convert("RGB")
    W, H = bg.size
    left = P["left_margin"]
    top = P["top_margin"]
    right = P["right_margin"]
    bottom = P["bottom_margin"]
    S = float(P["font_size"])
    line_spacing = float(P["line_spacing"])
    jitter_x = float(P["perturb_x_sigma"])
    jitter_y = float(P["perturb_y_sigma"])
    angle_sigma = math.degrees(float(P["perturb_theta_sigma"]))
    size_sigma = float(P["font_size_sigma"])
    ws = float(P["word_spacing"]) / S
    ws_sigma = float(P["word_spacing_sigma"]) / S
    line_sigma = float(P["line_spacing_sigma"])

    maxw = W - left - right
    ascent = FB.asc_em * S

    lines = layout_document(text, maxw / S, math_font, ws, ws_sigma)
    mi = FB.index_of_font(math_font) if (math_font and FORCE_FORMULA_FONT) else None

    # 纸上的横线：字坐上去，别浮在行间
    rule_ys = detect_hlines(bg_path) if align_lines else []
    rule_ys = [y for y in rule_ys if left > 0 and y >= top and y <= H - bottom * 0.6]

    pages: List[Image.Image] = []
    page = bg.copy()
    y = rule_ys[0] if rule_ys else top + ascent
    rule_i = 0
    prev_desc = 0.0
    prev_y = None
    started = False
    dirty = [False]

    def flush():
        nonlocal page, rule_i, prev_y
        pages.append(page)
        page = bg.copy()
        rule_i = 0
        prev_y = None
        dirty[0] = False

    for items, ind, blank in lines:
        if blank:
            if started:
                if rule_ys:
                    rule_i += 1
                    if rule_i >= len(rule_ys):
                        flush()
                        y = rule_ys[0] if rule_ys else top + ascent
                    else:
                        y = rule_ys[rule_i]
                else:
                    y += line_spacing * 0.72
            continue
        row_asc = row_desc = 0.0
        for it in items:
            row_asc = max(row_asc, it.box.asc)
            row_desc = max(row_desc, it.box.desc)

        if rule_ys:
            # 坐线模式：每行基线 = 下一根横线
            if started:
                rule_i += 1
            # 高的公式行向上占地方，撑到上一行就往下让一根线
            # 阈值给足一点（0.15em），否则分子会伸到上一行的字里去
            while (rule_i < len(rule_ys) and prev_y is not None and
                   rule_ys[rule_i] - row_asc * S < prev_y + prev_desc * S + 0.15 * S):
                rule_i += 1
            if rule_i >= len(rule_ys):
                flush()
                if max_pages and len(pages) >= max_pages:
                    started = False
                    break
                rule_i = 0
            y = rule_ys[rule_i]
            if y - row_asc * S < 10 and dirty[0]:
                flush()
                if max_pages and len(pages) >= max_pages:
                    started = False
                    break
                rule_i = 0
                y = rule_ys[0]
            prev_y = y
        else:
            step = line_spacing + (rng.gauss(0, line_sigma) if line_sigma else 0.0)
            if started:
                if y + step > H - bottom - row_desc * S:
                    flush()
                    y = top + ascent
                    prev_desc = 0.0
                    step = 0.0
                    if max_pages and len(pages) >= max_pages:
                        started = False
                        break
            else:
                step = 0.0
            y += step

        x = left + ind * S
        cur_w = sum(it.box.w for it in items) * S
        limit_w = W - right - 6
        over = (x + cur_w) > limit_w
        shrink = 1.0
        if over and dirty[0]:
            # 这行超出右边距：能缩的缩一点，实在缩不下才换页
            if cur_w > 0:
                shrink = min(0.90, (limit_w - x) / cur_w)
            if shrink < 0.72:
                flush()
                if max_pages and len(pages) >= max_pages:
                    started = False
                    break
                rule_i = 0
                y = rule_ys[0] if rule_ys else top + ascent
                prev_y = y if rule_ys else prev_y
                shrink = 1.0
            elif shrink != 1.0:
                items = [Item(it.box.scaled(shrink), it.kind, it.text) for it in items]
        for it in items:
            b = it.box
            if it.kind == "math":
                FB.force = mi
                draw_box(page, b, x, y + rng.gauss(0, 0.8), S, color, 0.12, rng,
                         angle_sigma=angle_sigma)
                FB.force = None
            else:
                dx = rng.gauss(0, jitter_x)
                dy = rng.gauss(0, jitter_y)
                sc = 1.0 + rng.gauss(0, size_sigma / S)
                paint_glyph(page, it.text, S * sc, x + dx, y + dy, color, rng,
                            angle_sigma=angle_sigma, ink_var=0.12)
            x += b.w * S
            dirty[0] = True
        prev_desc = row_desc
        started = True
    if dirty[0] or not pages:
        pages.append(page)

    paths = []
    d = os.path.dirname(os.path.abspath(out_prefix))
    if d:
        os.makedirs(d, exist_ok=True)

    # 不覆盖旧图：重名就自动加 (2)/(3)/… 后缀，整组页面用同一个后缀
    multi = len(pages) > 1
    stem = out_prefix
    if not overwrite:
        stem = _unique_stem(out_prefix, page_count=len(pages), multi=multi)

    for i, pg in enumerate(pages, 1):
        p = f"{stem}_{i}.png" if multi else f"{stem}.png"
        pg.save(p, quality=quality)
        paths.append(p)
    return paths


def _unique_stem(stem: str, page_count: int, multi: bool) -> str:
    """找一个还没被占用的输出前缀；已存在就依次试 stem(2)、stem(3)…"""
    def taken(s: str) -> bool:
        if multi:
            return any(os.path.exists(f"{s}_{i}.png") for i in range(1, page_count + 1))
        return os.path.exists(f"{s}.png")

    if not taken(stem):
        return stem
    n = 2
    while taken(f"{stem}({n})"):
        n += 1
        if n > 9999:
            raise RuntimeError(f"输出名冲突太多：{stem}")
    return f"{stem}({n})"


if __name__ == "__main__":
    demo = """
一、导数与微分的基本公式

设函数 $y=f(x)$ 在点 $x_0$ 处可导，则其导数定义为
$f'(x_0)=\\lim_{\\Delta x \\to 0}\\frac{f(x_0+\\Delta x)-f(x_0)}{\\Delta x}$

常用公式：
$(x^n)'=nx^{n-1},\\quad (e^x)'=e^x,\\quad (\\ln x)'=\\frac{1}{x}$

二、定积分与牛顿-莱布尼茨公式

$\\int_{a}^{b} f(x)dx = F(b)-F(a)$，其中 $F'(x)=f(x)$。

例：求 $\\int_{0}^{1} x^2 dx$ 的值。
解：$\\int_{0}^{1} x^2 dx = \\left[\\frac{x^3}{3}\\right]_{0}^{1}=\\frac{1}{3}$

三、一元二次方程求根公式

$x=\\frac{-b \\pm \\sqrt{b^2-4ac}}{2a}$，判别式 $\\Delta = b^2-4ac$。

$\\sum_{i=1}^{n} i = \\frac{n(n+1)}{2}$，$\\sqrt[3]{8}=2$，$\\sin^2\\theta+\\cos^2\\theta=1$
"""
    FB.set_primary("云烟")
    print(render(demo.strip(), os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                           "out", "demo_math"),
                 params=load_params("1")))
