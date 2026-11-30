# -*- coding: utf-8 -*-
"""make.py — 把一篇「中文 + $公式$」的文本渲染成手写页图。

排版参数直接读原「手写模拟器 v2.2」的 Parameter\\背景N.json，
所以出图用的就是它那套默认格式。

例：
    python make.py note.txt
    python make.py note.txt -o out/note --font 云烟 --bg 2 --seed 7
"""
import argparse
import sys

from render_page import BACKGROUNDS, load_params, render
from hwmath import FB, use_hand_strokes


def main():
    ap = argparse.ArgumentParser(description="手写风笔记生成器（支持 LaTeX 公式）")
    ap.add_argument("src", help="输入文本文件（UTF-8），$...$ 里写公式")
    ap.add_argument("-o", "--out", default=None, help="输出前缀，默认与输入同名")
    ap.add_argument("--font", default="云烟",
                    choices=["李国夫", "青叶", "云烟", "义启"], help="正文手写字体")
    ap.add_argument("--math-font", default=None,
                    help="大符号（∫ ∑ √ ∞…）专用字体；不给就与正文同一支手写笔")
    ap.add_argument("--math-hand", action="store_true",
                    help="大符号改用手绘笔画（不用字体）")
    ap.add_argument("--bg", default="1", choices=list(BACKGROUNDS),
                    help="背景纸 1/2/3，同时套用它的默认排版参数")
    ap.add_argument("--size", type=int, default=0, help="覆盖字号（默认用参数文件的）")
    ap.add_argument("--spacing", type=int, default=0, help="覆盖行距")
    ap.add_argument("--seed", type=int, default=2026, help="随机种子（换一版手抖）")
    ap.add_argument("--pages", type=int, default=0, help="最多几页，0=不限")
    args = ap.parse_args()

    with open(args.src, "r", encoding="utf-8-sig") as f:
        text = f.read()

    if args.font != "李国夫":
        FB.set_primary(args.font)
    if args.math_hand:
        use_hand_strokes(True)
    elif args.math_font:
        FB.set_math_font(args.math_font)

    P = load_params(args.bg)
    if args.size:
        P["font_size"] = args.size
    if args.spacing:
        P["line_spacing"] = args.spacing

    prefix = args.out or (args.src.rsplit(".", 1)[0] + "_hand")
    paths = render(
        text,
        prefix,
        bg_path=BACKGROUNDS[args.bg],
        params=P,
        seed=args.seed,
        max_pages=args.pages,
        math_font=args.math_font,
    )
    for p in paths:
        print(p)


if __name__ == "__main__":
    main()
