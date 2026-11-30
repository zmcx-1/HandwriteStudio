# -*- coding: utf-8 -*-
"""make_docx.py — 把手写页图打包成 Word（每页一张，A4 满幅）

用法：
    python make_docx.py out\\check_1.png out\\check_2.png
    python make_docx.py out\\check_*.png -o out\\笔记.docx
    python make_docx.py out\\check_1.png --margin 10        # 留 10mm 白边
    python make_docx.py out\\check_1.png --paper a4-land    # 横版
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

from docx import Document
from docx.shared import Cm, Emu
from PIL import Image

PAPERS = {
    "a4":      (21.0, 29.7),
    "a4-land": (29.7, 21.0),
    "b5":      (17.6, 25.0),
    "letter":  (21.59, 27.94),
}   # 单位：厘米


def collect(patterns):
    out = []
    for p in patterns:
        if any(c in p for c in "*?["):
            out.extend(sorted(glob.glob(p)))
        elif os.path.isdir(p):
            for ext in ("png", "jpg", "jpeg", "bmp"):
                out.extend(sorted(glob.glob(os.path.join(p, f"*.{ext}"))))
        else:
            out.append(p)
    seen, uniq = set(), []
    for f in out:
        a = os.path.abspath(f)
        if a not in seen and os.path.exists(a):
            seen.add(a)
            uniq.append(a)
    return uniq


def main():
    ap = argparse.ArgumentParser(description="手写页图 → Word")
    ap.add_argument("images", nargs="+", help="图片路径 / 通配符 / 文件夹")
    ap.add_argument("-o", "--out", default=None, help="输出 docx（默认放在第一张图旁边）")
    ap.add_argument("--paper", default="a4", choices=list(PAPERS), help="纸张")
    ap.add_argument("--margin", type=float, default=0.0, help="四边留白（mm）")
    ap.add_argument("--break-page", action="store_true", default=True,
                    help="每张图一页（默认开）")
    ap.add_argument("--no-break", dest="break_page", action="store_false",
                    help="不分页，连续排")
    args = ap.parse_args()

    files = collect(args.images)
    if not files:
        sys.exit("没找到图片")

    pw_cm, ph_cm = PAPERS[args.paper]
    margin_cm = args.margin / 10.0          # --margin 给的是毫米
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(pw_cm)
    sec.page_height = Cm(ph_cm)
    m = Cm(margin_cm)
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = m
    sec.header_distance = sec.footer_distance = Cm(0)

    avail_w = pw_cm - 2 * margin_cm
    avail_h = ph_cm - 2 * margin_cm

    # 去掉默认段落的段前段后间距
    style = doc.styles["Normal"]
    style.paragraph_format.space_before = Emu(0)
    style.paragraph_format.space_after = Emu(0)
    style.paragraph_format.line_spacing = 1.0

    for i, f in enumerate(files):
        with Image.open(f) as im:
            iw, ih = im.size
        # 先按宽度铺满，再检查高度
        w_cm = avail_w
        h_cm = w_cm * ih / iw
        if h_cm > avail_h:
            h_cm = avail_h
            w_cm = h_cm * iw / ih
        p = doc.add_paragraph()
        p.alignment = 1  # 居中
        p.add_run().add_picture(f, width=Cm(w_cm), height=Cm(h_cm))
        if args.break_page and i < len(files) - 1:
            doc.add_page_break()

    out = args.out
    if not out:
        out = os.path.join(os.path.dirname(files[0]),
                           os.path.splitext(os.path.basename(files[0]))[0] + "_打包.docx")
    doc.save(out)
    print(f"共 {len(files)} 页 → {out}")


if __name__ == "__main__":
    main()
