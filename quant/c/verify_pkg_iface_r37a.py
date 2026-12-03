# coding: utf-8
"""R37-A · PKG-SHA2：注册表 2 号包（ma_cross 10/30，P20261130-C-0002）
四步验证入口。r35 走过 1 号、r36 走过 3 号，2 号尚未走过四步闭环。

用法：python -m c.verify_pkg_iface_r37a
"""
import sys

from c.verify_pkg_iface_r37 import run

if __name__ == "__main__":
    sys.exit(run(2))
