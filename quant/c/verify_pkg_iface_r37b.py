# coding: utf-8
"""R37-B · PKG-SHA5：注册表 4 号包（breakout n=55/exit_ma=20，P20261130-C-0004）
四步验证入口。该包尚未走过四步闭环。

用法：python -m c.verify_pkg_iface_r37b
"""
import sys

from c.verify_pkg_iface_r37 import run

if __name__ == "__main__":
    sys.exit(run(4))
