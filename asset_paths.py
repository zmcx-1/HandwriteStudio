# -*- coding: utf-8 -*-
"""asset_paths.py — 素材（字体 / 背景纸 / 参数）的定位

查找顺序：
1. 程序旁边（或 exe 同级）的 assets/ 目录  ← 发行版
2. 原「手写模拟器 v2.2」安装目录            ← 本机开发时
"""
from __future__ import annotations

import os
import sys

# 可选：指向自己的「手写模拟器 v2.2」安装目录；不设也没关系，放进 assets/ 就行
ORIGINAL_APP_DIR = os.environ.get("HANDWRITE_ORIGINAL_DIR", "")

FONT_FILES = ["李国夫手写体", "青叶手写体", "云烟体", "义启手写体"]


def app_dir() -> str:
    """程序所在目录（打包后是 exe 旁边，开发时是源码目录）"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _pick(*cands: str) -> str:
    for c in cands:
        if c and os.path.exists(c):
            return c
    return cands[-1]


ASSETS_DIR = os.environ.get("HANDWRITE_ASSETS") or os.path.join(app_dir(), "assets")


def _orig(sub: str) -> str:
    """原程序目录下的子目录（没设环境变量就返回空串）"""
    return os.path.join(ORIGINAL_APP_DIR, sub) if ORIGINAL_APP_DIR else ""


FONT_DIR = _pick(os.path.join(ASSETS_DIR, "fonts"), _orig("Fonts"))
BG_DIR = _pick(os.path.join(ASSETS_DIR, "background"), _orig("Background"))
PARAM_DIR = _pick(os.path.join(ASSETS_DIR, "parameter"), _orig("Parameter"))

BACKGROUNDS = {k: os.path.join(BG_DIR, f"背景{k}.jpg") for k in ("1", "2", "3")}
DEFAULT_BG = BACKGROUNDS["1"]


def font_path(name: str) -> str:
    return os.path.join(FONT_DIR, f"{name}.ttf")


def assets_ok() -> bool:
    """素材齐不齐（安装包 / 启动时自检用）"""
    need = [font_path(n) for n in FONT_FILES] + list(BACKGROUNDS.values())
    return all(os.path.exists(p) for p in need)
