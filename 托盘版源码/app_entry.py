# -*- coding: utf-8 -*-
"""混凝土试块留置系统 V3.0 启动器（托盘版）。

负责：
1. 首次运行时在 exe 同级目录准备 Temp.ini 与数据库文件；
2. 在系统托盘创建图标；
3. 接管主窗口关闭按钮：退出程序 / 最小化到托盘；
4. 执行原始业务代码（打包在 exe 内的 hcb_ui.bin）。
"""
import os
import sys
import marshal
import queue
import threading
import traceback

APP_TITLE = "混凝土试块留置系统 V3.0"


def _base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


APP_DIR = _base_dir()
BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
LOG_PATH = os.path.join(APP_DIR, "hcb_tray.log")


def _log(msg):
    if not os.environ.get("HCB_TRAY_LOG"):
        return
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass


DEFAULT_INI = """[天气配置]
地区 = 北京

[数据库文件名]
文件名 = 新建数据库.dat

[查询几天内到期试块]
数值 = 1

[邮件提醒]

[系统设置]
自动记录温度 = 1
邮件提醒 = 0
界面主题 = 浅色

[同养记录设置]
开始计算温度 = 当天

"""


def _ensure_runtime_files():
    ini_path = os.path.join(APP_DIR, "Temp.ini")
    if not os.path.exists(ini_path):
        with open(ini_path, "w", encoding="gbk", newline="\r\n") as f:
            f.write(DEFAULT_INI)
        _log("created Temp.ini")

    db_path = os.path.join(APP_DIR, "新建数据库.dat")
    if not os.path.exists(db_path):
        src = os.path.join(BUNDLE_DIR, "新建数据库.dat")
        if os.path.exists(src):
            import shutil

            shutil.copy2(src, db_path)
            _log("created database copy")


import tkinter as tk
from tkinter import ttk as _tkttk

_root = None
_tray_icon = None
_actions = queue.Queue()
_exiting = False
_icon_image = None


def _icon_path():
    for base in (BUNDLE_DIR, APP_DIR):
        p = os.path.join(base, "app.ico")
        if os.path.exists(p):
            return p
    return None


def _load_icon_image():
    global _icon_image
    if _icon_image is not None:
        return _icon_image
    path = _icon_path()
    if not path:
        return None
    try:
        from PIL import Image

        img = Image.open(path)
        img.load()
        _icon_image = img
    except Exception:
        _log("load icon failed:\n" + traceback.format_exc())
    return _icon_image


def _post(fn):
    def handler(icon=None, item=None):
        _actions.put(fn)

    return handler


def _restore_window():
    global _root
    if _root is None or _exiting:
        return
    try:
        _root.deiconify()
        _root.state("normal")
        _root.lift()
        _root.attributes("-topmost", True)
        _root.after(200, lambda: _root.attributes("-topmost", False))
        _root.focus_force()
    except Exception:
        _log("restore failed:\n" + traceback.format_exc())


def _hide_to_tray():
    global _root
    if _root is None or _exiting:
        return
    try:
        if _tray_icon is None:
            _root.iconify()
        else:
            _root.withdraw()
    except Exception:
        _log("hide failed:\n" + traceback.format_exc())


def _exit_app():
    global _exiting, _tray_icon
    if _exiting:
        return
    _exiting = True
    if _tray_icon is not None:
        try:
            _tray_icon.stop()
        except Exception:
            pass
        _tray_icon = None
    try:
        if _root is not None:
            _root.destroy()
    except Exception:
        _log("destroy failed:\n" + traceback.format_exc())


def _pump_actions():
    try:
        while True:
            fn = _actions.get_nowait()
            fn()
    except queue.Empty:
        pass
    if not _exiting and _root is not None:
        try:
            _root.after(150, _pump_actions)
        except Exception:
            pass


def _center_over_root(dlg, root):
    dlg.update_idletasks()
    try:
        rx, ry = root.winfo_rootx(), root.winfo_rooty()
        rw, rh = root.winfo_width(), root.winfo_height()
    except Exception:
        rx = ry = 0
        rw, rh = root.winfo_screenwidth(), root.winfo_screenheight()
    w, h = dlg.winfo_width(), dlg.winfo_height()
    x = rx + (rw - w) // 2
    y = ry + (rh - h) // 2
    x = max(0, min(x, root.winfo_screenwidth() - w))
    y = max(0, min(y, root.winfo_screenheight() - h))
    dlg.geometry("+%d+%d" % (x, y))


def _ask_close_action(root):
    """返回 'tray' / 'exit' / None。"""
    dlg = tk.Toplevel(root)
    dlg.title("关闭程序")
    dlg.resizable(False, False)
    dlg.transient(root)
    icon = _icon_path()
    if icon:
        try:
            dlg.iconbitmap(icon)
        except Exception:
            pass

    result = {"value": None}
    frame = _tkttk.Frame(dlg, padding=20)
    frame.pack(fill="both", expand=True)
    _tkttk.Label(
        frame,
        text="您要退出程序，还是最小化到系统托盘继续运行？",
        font=("Microsoft YaHei UI", 10),
    ).pack(anchor="w", pady=(0, 16))

    btns = _tkttk.Frame(frame)
    btns.pack(fill="x")

    def choose(value):
        result["value"] = value
        dlg.destroy()

    _tkttk.Button(
        btns,
        text="最小化到托盘",
        width=14,
        command=lambda: choose("tray"),
    ).pack(side="right", padx=(8, 0))
    _tkttk.Button(
        btns,
        text="退出程序",
        width=12,
        command=lambda: choose("exit"),
    ).pack(side="right")

    dlg.protocol("WM_DELETE_WINDOW", dlg.destroy)
    dlg.bind("<Escape>", lambda e: dlg.destroy())
    dlg.update_idletasks()
    _center_over_root(dlg, root)
    dlg.lift()
    dlg.grab_set()
    dlg.focus_force()
    dlg.wait_window()
    return result["value"]


def _on_close(root):
    value = _ask_close_action(root)
    _log("close dialog -> %r" % (value,))
    if value == "tray":
        _hide_to_tray()
    elif value == "exit":
        _exit_app()


def _setup_tray():
    global _tray_icon
    image = _load_icon_image()
    if image is None:
        return
    try:
        import pystray

        menu = pystray.Menu(
            pystray.MenuItem(
                "显示主界面", _post(_restore_window), default=True
            ),
            pystray.MenuItem("最小化到托盘", _post(_hide_to_tray)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出程序", _post(_exit_app)),
        )
        _tray_icon = pystray.Icon("hcb_v3", image, APP_TITLE, menu)
        _tray_icon.run_detached()
        _log("tray started")
    except Exception:
        _log("tray start failed:\n" + traceback.format_exc())


def _install_root(root):
    global _root
    if _root is not None:
        return
    _root = root
    icon = _icon_path()
    if icon:
        try:
            root.iconbitmap(icon)
        except Exception:
            pass
    try:
        root.protocol("WM_DELETE_WINDOW", lambda: _on_close(root))
    except Exception:
        _log("protocol setup failed:\n" + traceback.format_exc())
    root.after(150, _pump_actions)
    _setup_tray()


def _patch_tk():
    original_init = tk.Tk.__init__

    def patched_init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        try:
            _install_root(self)
        except Exception:
            _log("install root failed:\n" + traceback.format_exc())

    tk.Tk.__init__ = patched_init


def _load_main_code():
    for name in ("hcb_ui.bin", "hcb_ui.pyc"):
        path = os.path.join(BUNDLE_DIR, name)
        if not os.path.exists(path):
            continue
        with open(path, "rb") as f:
            data = f.read()
        if name.endswith(".pyc"):
            data = data[16:]
        return marshal.loads(data)
    raise RuntimeError("未找到主程序模块 hcb_ui.bin")


def main():
    os.chdir(APP_DIR)
    _ensure_runtime_files()
    _patch_tk()
    code = _load_main_code()
    env = {
        "__name__": "__main__",
        "__file__": os.path.join(APP_DIR, "hcb_ui.py"),
        "__package__": None,
        "__doc__": None,
        "__builtins__": __builtins__,
    }
    _log("start app, APP_DIR=%s" % APP_DIR)
    exec(code, env)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        msg = traceback.format_exc()
        _log("fatal:\n" + msg)
        try:
            import tkinter.messagebox as mb

            mb.showerror(APP_TITLE, "程序启动失败：\n\n" + msg)
        except Exception:
            pass
