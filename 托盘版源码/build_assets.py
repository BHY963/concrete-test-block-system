# -*- coding: utf-8 -*-
"""把完整源码下的 3 个 .py 编译成打包用的 Python 3.13 字节码。

产物（默认写入同目录 assets/）：
  hcb_core.pyc   标准 .pyc（16 字节头 + marshal）
  hcb_db.pyc     标准 .pyc
  hcb_ui.bin     去掉 16 字节头的纯 marshal 代码对象（app_entry.py 直接 marshal.loads 加载）

用法（在任意目录执行均可，需要 Python 3.13）：
  python build_assets.py            # 写入 assets/
  python build_assets.py --out DIR  # 写入指定目录（验证时可避免覆盖交付版字节码）

注意：执行后会覆盖 assets/ 里保留的交付版原始字节码（2026-10-17）。
要恢复交付版原始字节码：git checkout -- 托盘版源码/assets
"""
import argparse
import os
import py_compile
import shutil
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "完整源码")
DEFAULT_OUT = os.path.join(BASE, "assets")

MODULES = [
    ("hcb_core.py", "hcb_core.pyc", False),
    ("hcb_db.py", "hcb_db.pyc", False),
    ("hcb_ui.py", "hcb_ui.bin", True),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DEFAULT_OUT, help="输出目录（默认 assets/）")
    args = ap.parse_args()

    if sys.version_info[:2] != (3, 13):
        sys.exit("需要 Python 3.13（当前 %s）。" % sys.version.split()[0])

    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)

    old = os.getcwd()
    os.chdir(SRC)
    try:
        for src_name, dst_name, strip_header in MODULES:
            src = os.path.join(SRC, src_name)
            if not os.path.isfile(src):
                sys.exit("找不到源码：%s" % src)
            fd, tmp = tempfile.mkstemp(suffix=".pyc")
            os.close(fd)
            try:
                # 用相对文件名编译，避免字节码里嵌入本机绝对路径
                py_compile.compile(src_name, cfile=tmp, doraise=True)
                with open(tmp, "rb") as f:
                    data = f.read()
            finally:
                if os.path.exists(tmp):
                    os.remove(tmp)
            if strip_header:
                data = data[16:]
            dst = os.path.join(out, dst_name)
            with open(dst, "wb") as f:
                f.write(data)
            print("%-12s -> %s  (%d B)" % (src_name, dst_name, len(data)))
    finally:
        os.chdir(old)
    print("完成。修改后的代码已写入 %s" % out)


if __name__ == "__main__":
    main()
