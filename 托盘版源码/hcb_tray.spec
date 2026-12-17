# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [
    ("assets/hcb_ui.bin", "."),
    ("assets/hcb_core.pyc", "."),
    ("assets/hcb_db.pyc", "."),
    ("assets/新建数据库.dat", "."),
    ("assets/app.ico", "."),
]
binaries = []
hiddenimports = [
    "pystray",
    "pystray._win32",
    "PIL._tkinter_finder",
    "email.mime.multipart",
    "email.mime.text",
    "smtplib",
    "urllib.request",
    "urllib.parse",
    "sqlite3",
    "configparser",
    "ctypes",
]

for pkg in ("ttkbootstrap", "openpyxl", "access_parser", "lxml", "pystray"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    ["app_entry.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["numpy", "pandas", "scipy", "matplotlib", "tkinter.test"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="混凝土试块留置系统V3.0",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="assets/app.ico",
)
