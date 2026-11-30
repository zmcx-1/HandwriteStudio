# -*- coding: utf-8 -*-
"""handwrite_gui.py — 手写模拟器 · 公式版（桌面窗口）

把 make.py 的全套参数搬到一个窗口里：选文件 → 调参 → 预览 → 导出。
渲染放后台线程，界面不会卡。

双击 启动手写模拟器.bat 或直接：python handwrite_gui.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import traceback

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from hwmath import FB, use_hand_strokes
from render_page import BACKGROUNDS, load_params, render

if getattr(sys, "frozen", False):
    # PyInstaller 打包后 __file__ 指向临时解包目录，这里用 exe 自己的位置
    HERE = os.path.dirname(os.path.abspath(sys.executable))
else:
    HERE = os.path.dirname(os.path.abspath(__file__))

FONTS = ["李国夫", "青叶", "云烟", "义启"]
FONT_LABEL = {  # 下拉里显示友好名，内部还是原来那四个
    "李国夫": "李国夫",
    "青叶": "青叶",
    "云烟": "云烟（默认）",
    "义启": "义启手写体",
}
FONT_FROM_LABEL = {v: k for k, v in FONT_LABEL.items()}

MATH_MODES = ["跟正文一致", "Segoe Print", "手绘笔画"]

# (参数键, 中文名, 默认值)
FIELDS = [
    ("top_margin",         "上间距",         140),
    ("bottom_margin",      "下间距",          70),
    ("left_margin",        "左间距",         180),
    ("right_margin",       "右间距",         100),
    ("word_spacing",       "字间距",           5),
    ("line_spacing",       "行间距",         143),
    ("word_spacing_sigma", "字间距扰动",       2),
    ("line_spacing_sigma", "行间距扰动",       0),
    ("font_size_sigma",    "字号扰动",         2),
    ("font_size",          "字体大小",       100),
    ("perturb_x_sigma",    "横向扰动",         3),
    ("perturb_y_sigma",    "纵向扰动",         3),
    ("perturb_theta_sigma", "旋转扰动",      0.05),
]

UI_FONT = ("Microsoft YaHei UI", 9)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("手写模拟器 · 公式版")
        self.geometry("1180x760")
        self.minsize(980, 620)

        self.src_path = tk.StringVar(value="")
        self.out_prefix = tk.StringVar(value="")
        self.font_var = tk.StringVar(value=FONT_LABEL["云烟"])
        self.bg_var = tk.StringVar(value="背景1")
        self.math_var = tk.StringVar(value=MATH_MODES[0])
        self.seed_var = tk.StringVar(value="2026")
        self.preview_w = tk.StringVar(value="500")
        self.status = tk.StringVar(value="就绪")
        self.params = {k: tk.StringVar(value=str(d)) for k, _, d in FIELDS}

        self._img = None          # 预览用，必须留住引用
        self._busy = False
        self._tmpdir = tempfile.mkdtemp(prefix="hwprev_")

        self._build()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------------- 界面 ----------------
    def _build(self):
        root = ttk.Frame(self, padding=10)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=0, minsize=430)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        left = ttk.Frame(root)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        right = ttk.Frame(root)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)

        self._build_files(left)
        self._build_params(left)
        self._build_actions(left)
        self._build_preview(right)
        self._build_status(right)
        self._style()

    def _style(self):
        st = ttk.Style(self)
        try:
            st.theme_use("vista")
        except tk.TclError:
            pass

    def _build_files(self, parent):
        box = ttk.LabelFrame(parent, text="文件", padding=8)
        box.pack(fill="x", pady=(0, 8))
        box.columnconfigure(1, weight=1)

        ttk.Button(box, text="选择文件", width=10,
                   command=self.pick_src).grid(row=0, column=0, sticky="w")
        ttk.Entry(box, textvariable=self.src_path).grid(row=0, column=1,
                                                        columnspan=2, sticky="ew", padx=(6, 0))

        ttk.Button(box, text="输出文件夹", width=10,
                   command=self.pick_out).grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(box, textvariable=self.out_prefix).grid(row=1, column=1,
                                                          columnspan=2, sticky="ew",
                                                          padx=(6, 0), pady=(6, 0))

        self.out_hint = ttk.Label(box, text="选好文件和输出文件夹后，这里会显示将要生成的文件名",
                                  font=("Microsoft YaHei UI", 8), foreground="#7a7a7a",
                                  wraplength=400, justify="left")
        self.out_hint.grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))

    def _build_params(self, parent):
        box = ttk.LabelFrame(parent, text="排版参数", padding=8)
        box.pack(fill="x", pady=(0, 8))
        box.columnconfigure(1, weight=1)
        box.columnconfigure(3, weight=1)

        ttk.Label(box, text="字体", font=UI_FONT).grid(row=0, column=0, sticky="w")
        ttk.Combobox(box, textvariable=self.font_var, state="readonly", width=13,
                     values=[FONT_LABEL[f] for f in FONTS]).grid(
            row=0, column=1, sticky="ew", padx=(4, 12), pady=2)

        ttk.Label(box, text="背景", font=UI_FONT).grid(row=0, column=2, sticky="w")
        ttk.Combobox(box, textvariable=self.bg_var, state="readonly", width=10,
                     values=[f"背景{i}" for i in sorted(BACKGROUNDS)]).grid(
            row=0, column=3, sticky="ew", padx=(4, 0), pady=2)

        # 参数两列排布
        row = 1
        for i, (key, label, _default) in enumerate(FIELDS):
            col = (i % 2) * 2
            if i % 2 == 0 and i:
                row += 1
            ttk.Label(box, text=label, font=UI_FONT).grid(
                row=row, column=col, sticky="w", pady=2)
            ttk.Entry(box, textvariable=self.params[key], width=10).grid(
                row=row, column=col + 1, sticky="ew", padx=(4, 12), pady=2)

        row += 1
        ttk.Label(box, text="大符号", font=UI_FONT).grid(row=row, column=0, sticky="w", pady=(4, 2))
        ttk.Combobox(box, textvariable=self.math_var, state="readonly", width=13,
                     values=MATH_MODES).grid(row=row, column=1, sticky="ew",
                                             padx=(4, 12), pady=(4, 2))

        ttk.Label(box, text="种子", font=UI_FONT).grid(row=row, column=2, sticky="w", pady=(4, 2))
        ttk.Entry(box, textvariable=self.seed_var, width=10).grid(
            row=row, column=3, sticky="ew", padx=(4, 0), pady=(4, 2))

        row += 1
        ttk.Label(box, text="预览宽度", font=UI_FONT).grid(row=row, column=0, sticky="w", pady=2)
        ttk.Entry(box, textvariable=self.preview_w, width=10).grid(
            row=row, column=1, sticky="ew", padx=(4, 12), pady=2)
        ttk.Button(box, text="恢复默认", width=10,
                   command=self.reset_params).grid(row=row, column=2, columnspan=2,
                                                   sticky="e", pady=2)

    def _build_actions(self, parent):
        box = ttk.Frame(parent)
        box.pack(fill="x", pady=(0, 8))

        self.btn_preview = ttk.Button(box, text="预览", command=self.do_preview)
        self.btn_preview.pack(side="left")
        self.btn_export = ttk.Button(box, text="导出全部", command=self.do_export)
        self.btn_export.pack(side="left", padx=6)
        ttk.Button(box, text="保存参数", command=self.save_params).pack(side="left", padx=(12, 0))
        ttk.Button(box, text="加载参数", command=self.load_params).pack(side="left", padx=6)

    def _build_preview(self, parent):
        bar = ttk.Frame(parent)
        bar.grid(row=0, column=0, sticky="ew")
        ttk.Label(bar, text="预览", font=("Microsoft YaHei UI", 10, "bold")).pack(side="left")
        self.preview_info = ttk.Label(bar, text="", font=UI_FONT, foreground="#666")
        self.preview_info.pack(side="right")

        wrap = ttk.Frame(parent, relief="sunken", borderwidth=1)
        wrap.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(wrap, background="#e9e9e9", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vs = ttk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview)
        vs.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=vs.set)

        self.canvas.bind("<Configure>", lambda e: self._redraw())
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self._page_counter = 0
        self.pages: list[str] = []

    def _build_status(self, parent):
        bar = ttk.Frame(parent)
        bar.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        bar.columnconfigure(1, weight=1)

        ttk.Label(bar, textvariable=self.status, font=UI_FONT,
                  foreground="#444", width=26).grid(row=0, column=0, sticky="w")

        holder = tk.Frame(bar, height=7, bg="#dcdcdc")
        holder.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        holder.grid_propagate(False)
        self.pb = tk.Canvas(holder, height=7, bg="#dcdcdc", highlightthickness=0)
        self.pb.pack(fill="both", expand=True)
        self.pb.bind("<Configure>", lambda e: self._draw_pb())
        self._pb_val = 0.0

    def _set_progress(self, v: float):
        self._pb_val = max(0.0, min(100.0, float(v)))
        self._draw_pb()

    def _draw_pb(self):
        c = self.pb
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w <= 1:
            return
        c.create_rectangle(0, 0, w, h, fill="#dcdcdc", outline="")
        fw = int(w * self._pb_val / 100.0)
        if fw > 0:
            c.create_rectangle(0, 0, fw, h, fill="#3ba55d", outline="")

    # ---------------- 行为 ----------------
    def pick_src(self):
        p = filedialog.askopenfilename(
            title="选择文本文件",
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")],
            initialdir=HERE)
        if not p:
            return
        self.src_path.set(p)
        if not self.out_prefix.get().strip():
            self._reset_out_to_source_dir()
        self._update_out_hint()

    def _reset_out_to_source_dir(self):
        """没指定输出位置时，默认保存到 txt 旁边，免得默默跳到别处"""
        p = self.src_path.get().strip()
        base = os.path.splitext(os.path.basename(p))[0] if p else "page"
        folder = os.path.dirname(p) if p else os.path.join(HERE, "out")
        self.out_prefix.set(os.path.join(folder, base))

    def pick_out(self):
        """选一个文件夹，文件名自动用 txt 的名字（不再要求填前缀）"""
        start = os.path.dirname(self.out_prefix.get().strip()) or os.path.join(HERE, "out")
        d = filedialog.askdirectory(title="选择输出文件夹（图片会存到这里）",
                                    initialdir=start if os.path.isdir(start) else HERE)
        if not d:
            return
        p = self.src_path.get().strip()
        base = os.path.splitext(os.path.basename(p))[0] if p else "page"
        self.out_prefix.set(os.path.join(d.replace("/", "\\"), base))
        self._update_out_hint()

    def _update_out_hint(self, actual: str = ""):
        """把“到底会存成什么名字”直接写在界面上"""
        if actual:
            self.out_hint.configure(text=f"已生成：{actual}")
            return
        pre = self.out_prefix.get().strip()
        if not pre:
            self.out_hint.configure(text="还没选输出文件夹")
            return
        folder = os.path.dirname(pre) or "."
        name = os.path.basename(pre)
        self.out_hint.configure(text=f"将存入：{folder}\\  文件名：{name}_1.png、{name}_2.png …")

    def reset_params(self):
        for k, _lab, d in FIELDS:
            self.params[k].set(str(d))
        self.seed_var.set("2026")
        self.preview_w.set("500")
        self.font_var.set(FONT_LABEL["云烟"])
        self.bg_var.set("背景1")
        self.math_var.set(MATH_MODES[0])
        self.status.set("已恢复默认参数")

    def gather(self) -> dict:
        """把界面上的值收成 render() 要的 params"""
        bg_key = self.bg_var.get().replace("背景", "")
        P = load_params(bg_key)
        for k, label, _d in FIELDS:
            raw = self.params[k].get().strip()
            try:
                v = float(raw)
            except ValueError:
                raise ValueError(f"「{label}」不是数字：{raw!r}")
            P[k] = v
        return P

    def _set_busy(self, busy: bool, msg: str = ""):
        self._busy = busy
        state = "disabled" if busy else "normal"
        self.btn_preview.configure(state=state)
        self.btn_export.configure(state=state)
        if msg:
            self.status.set(msg)

    def _run(self, worker, done):
        """后台跑 worker()，完事在 UI 线程里调 done(result) / done(exception)"""
        def target():
            try:
                res = worker()
            except Exception as exc:          # noqa: BLE001
                self.after(0, lambda e=exc: done(e, True))
            else:
                self.after(0, lambda r=res: done(r, False))

        threading.Thread(target=target, daemon=True).start()

    def do_preview(self):
        if self._busy:
            return
        try:
            P = self.gather()
            src = self.src_path.get().strip()
            if not src or not os.path.exists(src):
                raise ValueError("先选一个 txt 文件")
            seed = int(float(self.seed_var.get()))
        except ValueError as e:
            messagebox.showwarning("参数不对", str(e))
            return

        font = FONT_FROM_LABEL[self.font_var.get()]
        math_mode = self.math_var.get()
        bg_key = self.bg_var.get().replace("背景", "")

        def worker():
            if font != "李国夫":
                FB.set_primary(font)
            else:
                FB.set_primary("李国夫")
            use_hand_strokes(False)
            FB.math_idx = -1
            if math_mode == "Segoe Print":
                FB.set_math_font("segoepr.ttf")
            elif math_mode == "手绘笔画":
                use_hand_strokes(True)

            with open(src, "r", encoding="utf-8-sig") as f:
                text = f.read()

            self.after(0, lambda: (self._set_progress(30),
                                   self.status.set("正在排版…")))
            prefix = os.path.join(self._tmpdir, "preview")
            paths = render(text, prefix,
                           bg_path=BACKGROUNDS[bg_key],
                           params=P,
                           seed=seed,
                           max_pages=1,
                           math_font="segoepr.ttf" if math_mode == "Segoe Print" else None,
                           quality=85)
            return paths

        self._set_busy(True, "预览渲染中…")
        self._set_progress(10)

        def done(res, failed):
            self._set_busy(False)
            if failed:
                self._set_progress(0)
                self.status.set("预览失败")
                messagebox.showerror("渲染出错", f"{type(res).__name__}: {res}")
                return
            self.pages = list(res)
            self._page_counter = 0
            self._set_progress(100)
            self.status.set(f"预览完成（{len(self.pages)} 页）")
            self._redraw()

        self._run(worker, done)

    def do_export(self):
        if self._busy:
            return
        try:
            P = self.gather()
            src = self.src_path.get().strip()
            if not src or not os.path.exists(src):
                raise ValueError("先选一个 txt 文件")
            seed = int(float(self.seed_var.get()))
            prefix = self.out_prefix.get().strip()
            if not prefix:
                self._reset_out_to_source_dir()
                prefix = self.out_prefix.get().strip()
            # 用户把整个文件夹填进来了？自动补上 txt 的名字，否则会写到父目录去
            if os.path.isdir(prefix) or prefix.endswith(("\\", "/")):
                base = os.path.splitext(os.path.basename(src))[0]
                prefix = os.path.join(prefix.rstrip("\\/"), base)
                self.out_prefix.set(prefix)
        except ValueError as e:
            messagebox.showwarning("参数不对", str(e))
            return

        font = FONT_FROM_LABEL[self.font_var.get()]
        math_mode = self.math_var.get()
        bg_key = self.bg_var.get().replace("背景", "")

        out_dir = os.path.dirname(prefix) or "."
        try:
            os.makedirs(out_dir, exist_ok=True)
            probe = os.path.join(out_dir, ".hw_write_test")
            with open(probe, "w") as f:
                f.write("x")
            os.remove(probe)
        except OSError as e:
            messagebox.showerror("输出文件夹写不进去",
                                 f"{out_dir}\n\n{type(e).__name__}: {e}\n\n"
                                 f"换个文件夹试试（比如桌面或 D 盘自己的目录）。")
            return
        self._update_out_hint()

        def worker():
            FB.set_primary(font)
            use_hand_strokes(False)
            FB.math_idx = -1
            if math_mode == "Segoe Print":
                FB.set_math_font("segoepr.ttf")
            elif math_mode == "手绘笔画":
                use_hand_strokes(True)

            with open(src, "r", encoding="utf-8-sig") as f:
                text = f.read()

            self.after(0, lambda: (self._set_progress(40),
                                   self.status.set("正在渲染全部页面…")))
            return render(text, prefix,
                          bg_path=BACKGROUNDS[bg_key],
                          params=P,
                          seed=seed,
                          max_pages=0,
                          math_font="segoepr.ttf" if math_mode == "Segoe Print" else None)

        self._set_busy(True, "导出中…")
        self._set_progress(15)

        def done(res, failed):
            self._set_busy(False)
            if failed:
                self._set_progress(0)
                self.status.set("导出失败")
                messagebox.showerror("导出出错", f"{type(res).__name__}: {res}")
                return
            self.pages = list(res)
            self._page_counter = 0
            self._set_progress(100)
            self.status.set(f"已导出 {len(self.pages)} 页")
            self._redraw()
            names = ", ".join(os.path.basename(p) for p in res)
            self._update_out_hint(f"{os.path.dirname(res[0])}　→　{names}")
            if messagebox.askyesno("导出完成",
                                   f"共 {len(self.pages)} 页，存在：\n{os.path.dirname(res[0])}\n\n"
                                   f"文件名：\n{names}\n\n打开文件夹？"):
                os.startfile(os.path.dirname(os.path.abspath(res[0])))

        self._run(worker, done)

    # ---------------- 预览绘制 ----------------
    def _on_wheel(self, event):
        if len(self.pages) > 1:
            if event.delta < 0 and self._page_counter < len(self.pages) - 1:
                self._page_counter += 1
                self._redraw()
            elif event.delta > 0 and self._page_counter > 0:
                self._page_counter -= 1
                self._redraw()

    def _redraw(self):
        c = self.canvas
        c.delete("all")
        if not self.pages:
            c.create_text(c.winfo_width() // 2, 60, text="选好文件，点「预览」",
                          fill="#999", font=("Microsoft YaHei UI", 11))
            return
        path = self.pages[min(self._page_counter, len(self.pages) - 1)]
        try:
            im = Image.open(path)
        except Exception:
            return
        cw = max(200, c.winfo_width() - 16)
        ch = max(200, c.winfo_height() - 16)
        try:
            cap = max(200, int(float(self.preview_w.get())))
        except ValueError:
            cap = 500
        cw = min(cw, cap)
        scale = min(cw / im.width, ch / im.height)
        if scale > 1:
            scale = 1.0
        size = (max(1, int(im.width * scale)), max(1, int(im.height * scale)))
        im = im.resize(size, Image.LANCZOS)
        self._img = ImageTk.PhotoImage(im)
        c.create_image(c.winfo_width() // 2, ch // 2, image=self._img, anchor="center")
        c.configure(scrollregion=(0, 0, size[0], size[1]))
        n = len(self.pages)
        self.preview_info.configure(
            text=f"第 {self._page_counter + 1}/{n} 页" + ("　（滚轮翻页）" if n > 1 else ""))

    # ---------------- 参数存档 ----------------
    def save_params(self):
        p = filedialog.asksaveasfilename(
            title="保存参数", defaultextension=".json",
            filetypes=[("参数文件", "*.json")],
            initialdir=HERE)
        if not p:
            return
        try:
            from hwmath import FORCE_FORMULA_FONT  # noqa: F401
        except Exception:
            pass
        data = {k: self.params[k].get() for k, _, _ in FIELDS}
        data["font"] = FONT_FROM_LABEL[self.font_var.get()]
        data["bg"] = self.bg_var.get().replace("背景", "")
        data["math"] = self.math_var.get()
        data["seed"] = self.seed_var.get()
        data["preview_w"] = self.preview_w.get()
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.status.set(f"参数已保存：{os.path.basename(p)}")

    def load_params(self):
        p = filedialog.askopenfilename(
            title="加载参数", filetypes=[("参数文件", "*.json")],
            initialdir=HERE)
        if not p:
            return
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            messagebox.showerror("读取失败", str(e))
            return
        for k, _lab, _d in FIELDS:
            if k in data:
                self.params[k].set(str(data[k]))
        if data.get("font") in FONT_LABEL:
            self.font_var.set(FONT_LABEL[data["font"]])
        if data.get("bg"):
            self.bg_var.set(f"背景{data['bg']}")
        if data.get("math") in MATH_MODES:
            self.math_var.set(data["math"])
        if "seed" in data:
            self.seed_var.set(str(data["seed"]))
        if "preview_w" in data:
            self.preview_w.set(str(data["preview_w"]))
        self.status.set(f"参数已加载：{os.path.basename(p)}")

    def _on_close(self):
        try:
            for f in os.listdir(self._tmpdir):
                os.remove(os.path.join(self._tmpdir, f))
            os.rmdir(self._tmpdir)
        except Exception:
            pass
        self.destroy()


def _selftest():
    """打包后自检：确认 numpy / fontTools / 字体 / 渲染链路都正常。
    结果写进 exe 旁边的 selftest.log（窗口版没有控制台）。"""
    lines = []

    def log(msg):
        lines.append(str(msg))

    log(f"frozen={getattr(sys, 'frozen', False)}  HERE={HERE}")
    log(f"python={sys.version.split()[0]}")

    try:
        import asset_paths as A
        log(f"FONT_DIR={A.FONT_DIR}")
        log(f"BG_DIR={A.BG_DIR}")
        log(f"素材齐全={A.assets_ok()}")
    except Exception as e:
        log(f"ASSET FAIL: {e}")

    try:
        import numpy  # noqa: F401
        log(f"numpy OK {numpy.__version__}")
    except Exception as e:
        log(f"numpy FAIL: {e}")

    try:
        import fontTools  # noqa: F401
        log(f"fontTools OK {fontTools.version}")
    except Exception as e:
        log(f"fontTools FAIL: {e}")

    try:
        FB.set_primary("云烟")
        for i, p in enumerate(FB.paths):
            log(f"font[{i}] {os.path.basename(p)} cmap={len(FB.cmaps[i])}")
        log(f"greek pi -> {os.path.basename(FB.paths[FB.index_of(chr(0x3C0))])}")
        log(f"integral -> {os.path.basename(FB.paths[FB.index_of(chr(0x222B))])}")
    except Exception as e:
        log(f"FONT FAIL: {e}")

    try:
        from render_page import detect_hlines
        ys = detect_hlines(BACKGROUNDS["1"])
        log(f"detect_hlines -> {len(ys)} 条线")
    except Exception as e:
        log(f"HOURS FAIL: {e}")

    try:
        out = os.path.join(HERE, "_selftest")
        paths = render("测试 $x^2+\\frac{1}{2}$ 结束",
                       out, bg_path=BACKGROUNDS["1"], params=load_params("1"),
                       seed=1, max_pages=1)
        for p in paths:
            log(f"render OK {p} {os.path.getsize(p)} bytes")
            os.remove(p)
    except Exception as e:
        log(f"RENDER FAIL: {type(e).__name__}: {e}")
        log(traceback.format_exc())

    with open(os.path.join(HERE, "selftest.log"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    if "--selftest" in sys.argv:
        _selftest()
        return
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
