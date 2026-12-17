# 混凝土试块留置系统 V3.0 · 源码仓库

> 说明：本项目使用 AI 编程软件辅助开发。

本仓库保存**当前托盘最终版（V3.0）**的可读源码、托盘外壳与打包工程。交付目录＝上一级 `混凝土试块留置系统V3.0_单文件版\`（exe、`新建数据库.dat`、`Temp.ini`、`_temp\`）。

## 源码构成

V3.0 = 完整可读 `.py` 编译成 **Python 3.13 字节码** + `app_entry.py` 托盘外壳，由 PyInstaller 打成单文件 exe。

| 路径 | 作用 |
|---|---|
| `托盘版源码\app_entry.py` | 启动器：托盘图标、关闭询问、首次运行准备文件、加载主程序 |
| `托盘版源码\hcb_tray.spec` | PyInstaller 单文件打包配置（产物约 24.5 MB） |
| `托盘版源码\build_assets.py` | 把 `完整源码\*.py` 编译进 `assets\`（改 `.py` 后必跑，见 `开发说明.md`） |
| `托盘版源码\完整源码\` | **完整可读源码（对应交付 V3.0）**：`hcb_ui.py`、`hcb_core.py`、`hcb_db.py`、`启动开发版.bat`、`版本说明.txt` |
| `托盘版源码\assets\hcb_core.pyc` | 由 `完整源码\hcb_core.py` 编译（Python 3.13），`build_assets.py` 生成 |
| `托盘版源码\assets\hcb_db.pyc` | 由 `完整源码\hcb_db.py` 编译（Python 3.13），`build_assets.py` 生成 |
| `托盘版源码\assets\hcb_ui.bin` | 由 `完整源码\hcb_ui.py` 编译并去掉 16 字节头（`marshal` 直载），`build_assets.py` 生成 |
| `托盘版源码\assets\app.ico` | 程序 / 托盘图标 |
| `托盘版源码\assets\新建数据库.dat` | 空白 Access 数据库模板（首次运行复制到 exe 同级） |
| `托盘版源码\源码包说明.txt` | 打包环境、构建命令、运行时行为与开发注意点 |
| `开发说明.md` | 直接编辑 / 二次开发指南：开发运行、改 `.py` 后重编字节码、脱敏默认值差异 |
| `历史数据\`、`旧源码包备份_*.zip`、`反编译\`、`混凝土试块留置系统V3.0操作手册.docx` | 仅本机保留，不入库（`.gitignore` 已排除；手册随 Release 分发） |

## 关键事实

- 交付 exe 对应 **2026-10-17** 构建的 V3.0（24 539 369 B，2026-10-28 19:09 打包）。
- `完整源码\` 于 2026-12-15 由交付版字节码反编译还原并逐函数核对（core 24/24、db 20/20、ui 158/158 个代码对象）；已包含全部 V3.0 功能（委托登记、系统设置、表头筛选、天气自动更新/回填、到期调度、邮件提醒、开机自启等），可直接编辑修改。来源与差异见 `完整源码\版本说明.txt`。
- 默认值：城市 `北京`、库名 `新建数据库.dat`；数据库不设密码（`.dat` 不加密，任何能访问该文件的工具都可直接打开）。
- 2026-12-17 起已去除数据库密码：`完整源码\hcb_db.py` 及连接串不再含密码，模板库与本机交付库已清空密码，`assets/` 已重编、exe 已重打。
- 运行期数据在 exe 同级目录 `新建数据库.dat`（含用户写入的业务数据），改动前请备份。

## 直接编辑 / 二次开发

见 **`开发说明.md`**。要点：

```powershell
# 1. 开发运行（改 .py 直接看效果）
cd 托盘版源码\完整源码
python hcb_ui.py

# 2. 改完源码重新生成字节码并打包
cd ..
python build_assets.py
pyinstaller --noconfirm --clean hcb_tray.spec
```

- 只改托盘/打包（`app_entry.py`、`hcb_tray.spec`）时，跳过 `build_assets.py` 直接 `pyinstaller`。
- `build_assets.py` 会用源码编译结果覆盖 `assets/` 里的三个字节码文件；仓库内 `assets/` 即由本仓库源码生成，需要回退时用 `git checkout -- 托盘版源码/assets`。

## 重打包

```powershell
cd "托盘版源码"
py -3.13 -m venv .venv
.venv\Scripts\pip install ttkbootstrap==2.2.3 openpyxl==3.1.5 access_parser==0.0.6 pystray pillow pyinstaller
.venv\Scripts\pyinstaller.exe --noconfirm --clean hcb_tray.spec
# 产物：dist\混凝土试块留置系统V3.0.exe（约 24.5 MB）
```

## 注意

- `.pyc` / `.bin` 必须是 **Python 3.13** 字节码；用 3.11/3.12 打包会在托盘注入时崩。
- `assets\新建数据库.dat` 是空库模板，不是用户数据。
- 打包完把 exe 覆盖到上级目录，`新建数据库.dat` / `Temp.ini` 留在用户目录不要动。
- 单文件 exe 首次运行会在 exe 同目录生成 `Temp.ini`、`新建数据库.dat`、`_temp\`，exe 需放在可写目录。

## 许可

本项目采用 [MIT License](LICENSE) 开源。
