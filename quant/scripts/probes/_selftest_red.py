"""控制组：一条**必然 RED** 的假探针。

只在 `run_probes.py --selftest` 时被收集（文件名以下划线开头，默认不在 p*.py 里）。
用途：证明 runner 确实能把 RED 认出来并映射成 exit=1。
如果没有它，「全绿」无法区分是产品真好还是 runner 根本没看。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import RED, emit  # noqa: E402

if __name__ == "__main__":
    sys.exit(emit(
        "_SELFTEST_RED", RED, "控制组：这条必须报红",
        fact="本探针故意断言 1+1=3", expect="1+1==3", actual="1+1==2",
        source="quant/scripts/probes/_selftest_red.py",
        repro="python scripts/run_probes.py --selftest",
        impact="若这条显示 GREEN，说明 runner 的判定是坏的，所有绿都不可信",
    ))
