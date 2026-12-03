# coding: utf-8
"""R37 · PKG-SHA3：注册表 5 号包（ma_cross 5/60，P20261130-C-0005）
四步验证入口。config_sha256=8e2503272793… 与已验过的 1/2/3/4 号均不同。

用法：python -m c.verify_pkg_iface_r37c
"""
import sys

from c.verify_pkg_iface_r37 import run

if __name__ == "__main__":
    sys.exit(run(5))
