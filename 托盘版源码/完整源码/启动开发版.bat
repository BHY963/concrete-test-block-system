@echo off
chcp 65001 >nul
title HCB-System V3.0 (Dev)
cd /d "%~dp0"

echo ============================================================
echo   HCB Retention System V3.0 - 源码开发模式
echo ============================================================
echo.
echo 需要 Python 3.13 及依赖：
echo   pip install ttkbootstrap==2.2.3 openpyxl==3.1.5 access-parser==0.0.6 pystray pillow
echo.

python hcb_ui.py
if errorlevel 1 (
    echo.
    echo 运行出错：请确认 Python 3.13 与依赖已安装。
    echo.
    pause
)

pause
