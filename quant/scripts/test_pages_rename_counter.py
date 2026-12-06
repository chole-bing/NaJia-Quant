# -*- coding: utf-8 -*-
"""r59 · HR-78/TASK-8 第 5 个反例：物理改名（数据文件消失 → 页面必须显式说缺，
不许回退假数据、不许静默崩）。做完立即还原 + sha 断言 + P08/P15 复跑由收轮闸门覆盖。

判据：
  ① 改名期间 GET /api/factor/series?factor=f_total → 必须显式报错（ok=false 且带原因）
     或 ok=false/empty 且消息点名数据缺失 —— 二者其一才算「诚实降级」；
  ② 还原后 sha256 与改名前一致（不丢数据）；
  ③ 还原后同接口恢复 ok=true（页面回到正常路径）。
"""
import hashlib
import json
import shutil
import sys
import urllib.request
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SRC = QUANT / "d" / "out" / "f_daily.parquet"
BAK = SRC.with_suffix(".parquet.r59rename_bak")
BASE = "http://127.0.0.1:8877"

results = []


def rec(name, ok, detail):
    results.append((name, ok, detail))
    print(("[PASS] " if ok else "[RED  ] ") + name + " | " + detail)


def get_series():
    try:
        r = urllib.request.urlopen(BASE + "/api/factor/series?factor=f_total&tail=3", timeout=15)
        body = r.read().decode("utf-8")
        return r.status, json.loads(body)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    if not SRC.is_file():
        print("[FATAL] f_daily.parquet 不在，实验环境不对，拒绝跑", file=sys.stderr)
        return 2
    sha_before = sha(SRC)

    # 正常态基线
    code0, d0 = get_series()
    ok0 = bool((d0.get("data") or {}).get("ok", d0.get("ok")))
    rec("基线：数据在位时接口正常", code0 == 200 and ok0,
        "HTTP {0} ok={1}".format(code0, ok0))

    # 物理改名
    shutil.move(str(SRC), str(BAK))
    try:
        code1, d1 = get_series()
        payload = json.dumps(d1, ensure_ascii=False)
        # 判据修正（r59 第一版抓出的是自己判据的 bug）：信封 ok 只代表「请求送达」，
        # 诚实降级看 data.ok=False 且带 error_code/原因；或 HTTP 层直接 4xx/5xx。
        data1 = d1.get("data") or {}
        data_fail = (data1.get("ok") is False) and bool(data1.get("error_code") or data1.get("error") or data1.get("message"))
        explicit = code1 >= 400 or data_fail
        msg = payload[:180]
        rec("改名期间：接口显式报缺（不假数据/不崩）", explicit,
            "HTTP {0} data.ok={1} error_code={2} 响应={3}".format(
                code1, data1.get("ok"), data1.get("error_code"), msg))
    finally:
        # 还原
        shutil.move(str(BAK), str(SRC))

    sha_after = sha(SRC)
    rec("还原：文件字节级无损", sha_after == sha_before,
        "sha256 一致={0}".format(sha_after == sha_before))

    code2, d2 = get_series()
    ok2 = bool((d2.get("data") or {}).get("ok", d2.get("ok")))
    rec("还原后：接口恢复正常路径", code2 == 200 and ok2,
        "HTTP {0} ok={1}".format(code2, ok2))

    bad = [r for r in results if not r[1]]
    print("=" * 70)
    print("物理改名反例：PASS {0} / RED {1}".format(len(results) - len(bad), len(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
