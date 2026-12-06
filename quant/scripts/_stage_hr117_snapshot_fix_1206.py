# -*- coding: utf-8 -*-
"""_stage_hr117_snapshot_fix_1206.py · 给 snapshot 驱动脚本换上防锁写入。"""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "scripts" / "_stage_hr117_snapshot_1206.py"
src = p.read_text(encoding="utf-8-sig")

old = (
    'res = run_day(AS_OF, write=False, daily_path=str(DAILY))\n'
    'snap = res["limits_snapshot"]\n'
    'p = psnap.write_snapshot(snap)\n'
    'print("新快照 ->", p)\n'
)
new = (
    'res = run_day(AS_OF, write=False, daily_path=str(DAILY))\n'
    'snap = res["limits_snapshot"]\n'
    '# 瞬时锁规避：写 .new 再原子替换（重试 3 次，每次间隔 2 秒）\n'
    'import os, time\n'
    'target = out_dir / ("limits_" + snap["as_of"].replace("-", "") + ".json")\n'
    'tmp = out_dir / (target.name + ".new")\n'
    'tmp.write_text(json.dumps(snap, ensure_ascii=False, indent=2, default=str),\n'
    '               encoding="utf-8")\n'
    'p = target\n'
    'for _i in range(3):\n'
    '    try:\n'
    '        os.replace(tmp, target)\n'
    '        break\n'
    '    except PermissionError as e:\n'
    '        if _i == 2:\n'
    '            raise\n'
    '        print(f"替换被锁（第 {_i+1} 次），2 秒后重试: {e}")\n'
    '        time.sleep(2)\n'
    'print("新快照 ->", p)\n'
)
assert src.count(old) == 1, f"锚点失配 count={src.count(old)}"
p.write_text(src.replace(old, new), encoding="utf-8")
print("[OK] 防锁写入已注入")
