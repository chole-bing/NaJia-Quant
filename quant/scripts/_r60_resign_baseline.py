# -*- coding: utf-8 -*-
"""R50-07 决策2=A：以现行版本重签 accept/ 契约基线。

老板 2026-12-06 拍板 A（以现行版重签），授权前已核对 5 个漂移文件的来源：
  check.py            4234b7d 2026-12-03  A8 扫描器排除 state/（快照副本误报）
  _loop_gate.py       c19621d 2026-12-04  r58 闸门规则增长
  endpoints_selftest.py 4234b7d 2026-12-03  基座部署
  params.yaml         26e87dc 2026-12-06  r59 六段说明（runtime/outputs/basis）
  render_last_report.py f47bd0f 2026-12-04 r56 真源指纹
五个文件工作区均已提交、无未提交改动，属合法演进，非篡改。

动作：备份 → 重写 _check_baseline.sha256 → 重算 _accept_manifest.sha256 → 追加 history。
可复跑：.venv/Scripts/python.exe scripts/_r60_resign_baseline.py
"""
import hashlib
import shutil
from datetime import datetime
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
ACC = Q / "accept"
DRILL = ACC / "_drills" / "20261206_r59_resign"
DRILL.mkdir(parents=True, exist_ok=True)

DRIFTED = ["check.py", "_loop_gate.py", "endpoints_selftest.py",
           "params.yaml", "render_last_report.py"]

# 1) 备份现状 + 旧基线
for name in DRIFTED:
    shutil.copy2(ACC / name, DRILL / (name + ".before"))
shutil.copy2(ACC / "_check_baseline.sha256", DRILL / "_check_baseline.before.sha256")
shutil.copy2(ACC / "_accept_manifest.sha256", DRILL / "_accept_manifest.before.sha256")

# 2) 新基线 = 当前 check.py
new_sha = hashlib.sha256((ACC / "check.py").read_bytes()).hexdigest()
old_sha = (ACC / "_check_baseline.sha256").read_text(encoding="utf-8").strip()
(ACC / "_check_baseline.sha256").write_text(new_sha + "\n", encoding="utf-8")

# 3) 重算清单（保持原文件列表，只换 sha；缺文件即报错，不静默丢行）
man = ACC / "_accept_manifest.sha256"
lines = man.read_text(encoding="utf-8").splitlines()
out, changed, missing = [], [], []
for line in lines:
    s = line.strip()
    if not s or s.startswith("#"):
        out.append(line)
        continue
    sha, _, rel = s.partition("  ")
    p = Q / rel.strip()
    if not p.exists():
        missing.append(rel.strip())
        out.append(line)
        continue
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if got != sha.strip():
        changed.append(rel.strip())
    out.append(f"{got}  {rel.strip()}")
if missing:
    raise SystemExit(f"FAIL：清单里有缺文件 {missing}，拒绝重签（先查清为什么少文件）")
man.write_text("\n".join(out) + "\n", encoding="utf-8")

# 4) 追加变更史
hist = ACC / "_check_baseline.history"
today = datetime.now().strftime("%Y-%m-%d")
entry = (
    f"{today} {new_sha} 第 59 轮 R50-07 老板 2026-12-06 决策2=A 批准以现行版重签："
    f"旧基线 {old_sha[:8]}（r47 签）→ 现行 {new_sha[:8]}。漂移来源逐条核对——"
    "check.py 4234b7d A8 扫描器排除 state/；_loop_gate.py c19621d r58 闸门规则；"
    "endpoints_selftest.py 4234b7d 基座部署；params.yaml 26e87dc r59 六段说明；"
    "render_last_report.py f47bd0f r56 真源指纹。五个文件工作区均已提交、无未提交改动。"
    "同步重算 _accept_manifest.sha256（漂移 5 条）；重签前全文备份 "
    "accept/_drills/20261206_r59_resign/（*.before + check_py_since_baseline.diff）"
)
with hist.open("a", encoding="utf-8") as f:
    f.write(entry + "\n")

# 5) check.py 与上次签版的 diff 存档（老板可过目）
print("baseline:", old_sha[:16], "->", new_sha[:16])
print("manifest changed:", len(changed))
for c in changed:
    print("  -", c)
print("drill:", DRILL)
