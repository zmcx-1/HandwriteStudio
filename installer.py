# -*- coding: utf-8 -*-
"""installer.py — 手写模拟器 · 公式版 的安装程序

打包时把主程序和 assets 一起塞进 payload/，运行后复制到安装目录，
再建快捷方式、写卸载注册表项、生成 uninstall.bat。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback
import winreg

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_ID = "HandwriteStudio"
DISPLAY_NAME = "手写模拟器 · 公式版"
VERSION = "1.1.0"
PUBLISHER = "HandwriteStudio"
EXE_NAME = "HandwriteStudio.exe"

CREATE_NO_WINDOW = 0x08000000


def resource_dir() -> str:
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
    return os.path.dirname(os.path.abspath(__file__))


PAYLOAD = os.path.join(resource_dir(), "payload")
DEFAULT_TARGET = os.path.join(
    os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), APP_ID)


# ---------------------------------------------------------------- 系统集成


def make_shortcut(lnk_path: str, target: str, workdir: str, icon: str, desc: str):
    ps = (
        "$ws = New-Object -ComObject WScript.Shell\n"
        f'$s = $ws.CreateShortcut("{lnk_path}")\n'
        f'$s.TargetPath = "{target}"\n'
        f'$s.WorkingDirectory = "{workdir}"\n'
        f'$s.IconLocation = "{icon}"\n'
        f'$s.Description = "{desc}"\n'
        "$s.Save()\n"
    )
    fd, path = tempfile.mkstemp(suffix=".ps1")
    os.close(fd)
    try:
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write(ps)
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path],
            creationflags=CREATE_NO_WINDOW, check=False)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def write_registry(target: str):
    key_path = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_ID}"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as k:
        winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, DISPLAY_NAME)
        winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, VERSION)
        winreg.SetValueEx(k, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(k, "InstallLocation", 0, winreg.REG_SZ, target)
        winreg.SetValueEx(k, "DisplayIcon", 0, winreg.REG_SZ,
                          os.path.join(target, EXE_NAME))
        winreg.SetValueEx(k, "UninstallString", 0, winreg.REG_SZ,
                          os.path.join(target, "uninstall.bat"))
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
        size = 0
        for root, _dirs, files in os.walk(target):
            for f in files:
                try:
                    size += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
        winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, size // 1024)


UNINSTALL_BAT = r'''@echo off
chcp 65001 >nul
set "HERE=%~dp0"
set "HERE=%HERE:~0,-1%"
echo 正在卸载 手写模拟器 ...
del /f /q "%USERPROFILE%\Desktop\HandwriteStudio.lnk" 2>nul
del /f /q "%APPDATA%\Microsoft\Windows\Start Menu\Programs\HandwriteStudio.lnk" 2>nul
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\HandwriteStudio" /f >nul 2>&1
echo 快捷方式和注册表已清除，正在删除程序文件...
start "" /min cmd /c "timeout /t 2 >nul & rmdir /s /q ""%HERE%"""
exit /b
'''


# ---------------------------------------------------------------- 界面


class Setup(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{DISPLAY_NAME}  安装程序")
        self.resizable(False, False)
        self.geometry("560x330")

        self.target = tk.StringVar(value=DEFAULT_TARGET)
        self.desktop = tk.BooleanVar(value=True)
        self.startmenu = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value="点「开始安装」继续")
        self.busy = False

        pad = 16
        head = tk.Frame(self, bg="#2f6f4f", height=64)
        head.pack(fill="x")
        tk.Label(head, text=DISPLAY_NAME, bg="#2f6f4f", fg="white",
                 font=("Microsoft YaHei UI", 14, "bold")).pack(side="left", padx=pad, pady=12)
        tk.Label(head, text=f"v{VERSION}", bg="#2f6f4f", fg="#cfe8db",
                 font=("Microsoft YaHei UI", 9)).pack(side="right", padx=pad)

        body = tk.Frame(self)
        body.pack(fill="both", expand=True, padx=pad, pady=14)

        tk.Label(body, text="安装到：", font=("Microsoft YaHei UI", 9)).grid(
            row=0, column=0, sticky="w")
        ttk.Entry(body, textvariable=self.target, width=48).grid(
            row=0, column=1, sticky="ew", padx=(6, 6))
        ttk.Button(body, text="浏览", width=7, command=self.pick_dir).grid(row=0, column=2)
        body.columnconfigure(1, weight=1)

        tk.Checkbutton(body, text="创建桌面快捷方式", variable=self.desktop,
                       font=("Microsoft YaHei UI", 9)).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(10, 0))
        tk.Checkbutton(body, text="创建开始菜单快捷方式", variable=self.startmenu,
                       font=("Microsoft YaHei UI", 9)).grid(
            row=2, column=0, columnspan=3, sticky="w")

        tk.Label(body, text="装好后双击桌面图标即可使用，不需要另外装 Python。",
                 fg="#666", font=("Microsoft YaHei UI", 8)).grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(10, 0))

        self.pb = ttk.Progressbar(body, mode="determinate", maximum=100)
        self.pb.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(16, 6))

        tk.Label(body, textvariable=self.status, fg="#444",
                 font=("Microsoft YaHei UI", 9)).grid(
            row=5, column=0, columnspan=3, sticky="w")

        btns = tk.Frame(body)
        btns.grid(row=6, column=0, columnspan=3, sticky="e", pady=(14, 0))
        self.btn_install = ttk.Button(btns, text="开始安装", width=12, command=self.install)
        self.btn_install.pack(side="right")
        self.btn_cancel = ttk.Button(btns, text="退出", width=8, command=self.destroy)
        self.btn_cancel.pack(side="right", padx=(0, 8))

    def pick_dir(self):
        p = filedialog.askdirectory(title="选择安装目录")
        if p:
            self.target.set(os.path.join(p, APP_ID).replace("/", "\\"))

    def set_progress(self, v, msg=None):
        self.pb["value"] = v
        if msg:
            self.status.set(msg)

    def install(self):
        if self.busy:
            return
        target = self.target.get().strip()
        if not target:
            messagebox.showwarning("提示", "安装目录不能为空")
            return
        if not os.path.isdir(PAYLOAD):
            messagebox.showerror("出错", f"安装包内容缺失：{PAYLOAD}")
            return

        self.busy = True
        self.btn_install.configure(state="disabled")
        self.btn_cancel.configure(state="disabled")

        def work():
            os.makedirs(target, exist_ok=True)

            self.after(0, lambda: self.set_progress(10, "正在复制主程序…"))
            src_exe = os.path.join(PAYLOAD, EXE_NAME)
            shutil.copy2(src_exe, os.path.join(target, EXE_NAME))

            self.after(0, lambda: self.set_progress(40, "正在复制字体和背景纸…"))
            src_assets = os.path.join(PAYLOAD, "assets")
            dst_assets = os.path.join(target, "assets")
            shutil.copytree(src_assets, dst_assets, dirs_exist_ok=True)

            self.after(0, lambda: self.set_progress(70, "正在生成卸载程序…"))
            with open(os.path.join(target, "uninstall.bat"), "w",
                      encoding="utf-8-sig", newline="\r\n") as f:
                f.write(UNINSTALL_BAT)

            exe = os.path.join(target, EXE_NAME)
            icon = exe + ",0"
            self.after(0, lambda: self.set_progress(80, "正在创建快捷方式…"))
            if self.desktop.get():
                desk = os.path.join(os.path.expanduser("~"), "Desktop")
                make_shortcut(os.path.join(desk, f"{APP_ID}.lnk"),
                              exe, target, icon, DISPLAY_NAME)
            if self.startmenu.get():
                sm = os.path.join(os.environ.get("APPDATA", ""),
                                  r"Microsoft\Windows\Start Menu\Programs")
                os.makedirs(sm, exist_ok=True)
                make_shortcut(os.path.join(sm, f"{APP_ID}.lnk"),
                              exe, target, icon, DISPLAY_NAME)

            self.after(0, lambda: self.set_progress(92, "正在注册卸载信息…"))
            write_registry(target)
            return target, exe

        def run():
            try:
                res = work()
            except Exception as exc:  # noqa: BLE001
                self.after(0, lambda e=exc: self.failed(e))
            else:
                self.after(0, lambda r=res: self.done(*r))

        threading.Thread(target=run, daemon=True).start()

    def failed(self, exc):
        self.busy = False
        self.btn_install.configure(state="normal")
        self.btn_cancel.configure(state="normal")
        self.set_progress(0, "安装失败")
        messagebox.showerror("安装失败", f"{type(exc).__name__}: {exc}\n\n"
                                        f"{traceback.format_exc(limit=3)}")

    def done(self, target, exe):
        self.busy = False
        self.set_progress(100, f"安装完成：{target}")
        self.btn_cancel.configure(state="normal", text="关闭")
        if messagebox.askyesno("安装完成", "已装好。现在启动看看？"):
            try:
                os.startfile(exe)
            except OSError:
                pass
        self.destroy()


def main():
    Setup().mainloop()


if __name__ == "__main__":
    main()
