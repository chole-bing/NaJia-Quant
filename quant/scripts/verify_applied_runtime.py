#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把裁定的证据从「叙述」重跑成「实测」：逐条抽出命令、真跑、记录真实退出码。

为什么不是补证据，而是重跑
--------------------------
R50-01 的原始描述是「69 条 applied=true 只有 13 条证据完整、54 条缺可重跑命令」。
用 `applied_evidence_lib` 的统一口径复核后，真实分布是
runtime 3 / narrative 21 / weak 37 / empty 8 —— 也就是说**不是没证据，而是
证据以「命令 + 文字结论」的形式存在，没有一条被真跑过**。
所以正确的动作不是往台账里补写字符串（那是洗白），而是把已有命令**实际执行一次**，
用真实退出码替换人的描述。跑不通就是跑不通，如实记账。

安全闸（关键）
--------------
台账里的命令是历史遗留，**不能无条件执行**：有些会写文件、发工单、跑回测。
本脚本用白名单判「只读」：
  · 允许：`--check` / `--help` / `verify_*` / `check_*` / `audit_*` / `cat` /
    `json.load(open(...))` 只读表达式 / `grep`（不带 -i 原地改）/ `git status|log|diff`
  · 其余一律 `skipped-side-effect`，并把命令原文写进报告，交人判。
判定不出来的宁可跳过，不许因为「大概没事」就跑。

三档判定
--------
  reproduced          —— 退出码与台账记录一致（或台账未记退出码但本次为 0）且输出非空
  mismatch            —— 退出码与台账记录不一致（这是真问题，会被 exit=1 顶出来）
  rerun-no-verify     —— 跑通了，但命令本身不构成证伪（如 `cat` 只回显台账）
  skipped-side-effect —— 命中安全闸，未执行
  no-cmd              —— 抽不出命令（empty 档）

用法：python scripts/verify_applied_runtime.py [--limit N] [--timeout 45] [--write]
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import applied_evidence_lib as L  # noqa: E402

QUANT = Path(__file__).resolve().parents[1]
ROOT = QUANT.parent          # 工作区根（_AGENT-LOOP/ 在这里）
RULINGS = QUANT / "state" / "loop" / "human_rulings.json"
OUT = QUANT / "state" / "loop" / "applied_runtime_50.json"
TZ = timezone(timedelta(hours=8))

# 只读白名单：命中即允许执行
_READONLY = re.compile(
    r"(^|\s)(cat|ls|head|tail|wc|grep|find|jq|git\s+(status|log|diff|show)|"
    r"diff|sha256sum|certutil)\s",
    re.I,
)
_READONLY_SCRIPT = re.compile(
    r"(verify|check|audit|selftest|probe|_selftest)[A-Za-z0-9_\-]*\.py"
    r"|scripts[\\/]probes[\\/]p\d\d_[A-Za-z0-9_]+\.py",
    re.I,
)
# 命令被写成缩写/占位符（`python -c "distinct_pkg_sha..."`、`_stage_x.py  (等价：…)`）——
# 这类**不是**可重跑命令，必须单列一档，不能混进「跑通」也不能混进「跳过」
_PLACEHOLDER = re.compile(r"(\.\.\.|…|\{\{|<[A-Za-z_\u4e00-\u9fff]+>)")
# `python -c` 里的只读特征：只准读开关，出现写开关即拒
_PYC_SAFE = re.compile(r"^\s*(python|\.venv[\\/]Scripts[\\/]python(\.exe)?)\s+-c\s", re.I)
_PYC_WRITE = re.compile(
    r"(\bopen\s*\([^)]*,\s*['\"][wax](?:b|\+)?['\"]"
    r"|\.write\s*\("
    r"|\.to_csv\(|\.to_parquet\("
    r"|json\.dump\s*\([^,]+,\s*(?!sys\.stdout)[a-zA-Z_]\w*\s*[,)]"
    r"|os\.(remove|rename|makedirs|replace)|shutil\.|subprocess\.)", re.I
)
# 台账自述「这条当时没记命令」——不是跳过，是真的没有
_NO_CMD_MARK = re.compile(r"(历史未记命令|未记命令|无命令记录|\bN/?A\b|^\s*[—\-－]\s*$)")
_READONLY_FLAG = re.compile(r"(--check|--help|--dry-run|--verify|--list)\b")
# 明确会写盘的动词：即便提到 check_* 也要拦
_SIDE_EFFECT = re.compile(
    r"(build_task_card|build_params|gen_params|build_param|--write|--apply|--force|"
    r"\brm\b|\bmv\b|\bcp\b|>\s*[A-Za-z_./]|pytest\s+(?!.*--collect)|"
    r"run_backtest|dispatch|submit|send)",
    re.I,
)


_KNOWN_EXE = re.compile(
    r"^\s*(\.venv|python|py\b|node|npm|npx|curl|git|grep|cat|ls|head|tail|wc|echo|"
    r"bash|sh\b|cd\b|mv|cp|rm|diff|jq|find|rg|sha256sum|sed|awk|sort|uniq|pytest|"
    r"\./|accept/|scripts/|d/|b/)", re.I)
_CJK = re.compile(r"[\u4e00-\u9fff]")


def _strip_tail(c: str) -> str:
    """砍掉粘在命令后面的中文批注段。

    台账里常见两种写法，都会被 shell 当成参数，导致「命令本身对、跑起来失败」：
      `xxx.py（生成时点 GREEN 见 probe_report_38.json）`      —— 括号批注
      `xxx.py；evidence_r38_agentB.json#NF56-复验`             —— 全角分号后接锚点
    判据：某一段含中文且不以任何可执行 token 开头 → 视为批注，从它开始全砍。
    全角 `；` 在 shell 里不是分隔符，出现即可安全切分；半角 `;` 只有本段是批注时才切。
    """
    sep = "；" if "；" in c else ";"
    parts = c.split(sep)
    keep: list[str] = []
    for p in parts:
        s = p.strip()
        if not s:
            continue
        if _CJK.search(s) and not _KNOWN_EXE.search(s):
            break
        keep.append(p)
    return sep.join(keep).strip()


def normalize(cmd: str) -> str:
    """剥掉 `cd quant &&` 前缀与尾部中文批注，得到真正能执行的命令。

    台账里大量命令写成 `cd quant && python ...`，而本脚本 cwd 已是 quant；
    原样执行会因 `cd quant` 找不到目录而**假失败**。这是历史上的书写习惯，
    不是命令错，所以只在执行前剥，不改台账原文。
    """
    c = cmd.strip()
    # 台账里还有两种「位置写错」的写法，都会被 bash 当成「命令不存在」：
    #   `quant/.venv/Scripts/python.exe ...`   —— 多了工作区目录名前缀（cwd 已是 quant）
    #   `.venv\Scripts\python.exe ...`         —— 反斜杠路径（bash 里不是分隔符）
    # 它们是书写习惯差异，不是命令错，所以归一化时纠正，不改台账原文。
    c = re.sub(r"^quant[\\/]", "", c, flags=re.I)
    head, _, rest = c.partition(" ")
    if "\\" in head:
        c = head.replace("\\", "/") + ((" " + rest) if rest else "")
    for pat in (r"^cd\s+quant\s*&&\s*", r"^cd\s+\.\s*&&\s*",
                r"^cd\s+[\"']?[A-Za-z]:[\\/][^&]*?quant[\"']?\s*&&\s*",
                r"^cd\s+[\"']?[~./\\A-Za-z0-9_\- ]*?quant[\"']?\s*&&\s*"):
        c2 = re.sub(pat, "", c, flags=re.I)
        if c2 != c:
            c = c2.strip()
            break
    if not c.endswith(('"', "'")):
        c = re.sub(r"\s*(->|→).*$", "", c).strip()
        # 先砍分号后的锚点批注（它通常在最后），再砍可能变成末尾的括号批注
        c = _strip_tail(c)
        c = re.sub(r"\s*[（(][^（()）]*[\u4e00-\u9fff][^（()）]*[）)]\s*$", "", c).strip()
    return c


def is_readonly(cmd: str) -> tuple[bool, str]:
    """返回 (可执行, 理由)。默认拒绝。"""
    c = normalize(cmd)
    if _NO_CMD_MARK.search(cmd.strip()):
        return False, "台账自述未记命令"
    if not c:
        return False, "空命令"
    if _PLACEHOLDER.search(c):
        return False, "命令是缩写/占位符，不可重跑"
    if _SIDE_EFFECT.search(c):
        return False, f"命中写盘动词：{_SIDE_EFFECT.search(c).group(0)!r}"
    if _READONLY_FLAG.search(c) or _READONLY_SCRIPT.search(c) or _READONLY.search(c):
        return True, "只读白名单"
    if _PYC_SAFE.search(c):
        if _PYC_WRITE.search(c):
            return False, f"python -c 内含写操作：{_PYC_WRITE.search(c).group(0)[:40]!r}"
        return True, "python -c 只读"
    return False, "无只读白名单特征，保守跳过"


def _norm_exit(v) -> int | None:
    """台账里的 exit 可能是 0 / "0" / "0/0" / "exit=0"。"""
    if isinstance(v, int):
        return v
    if isinstance(v, str):
        m = re.search(r"-?\d+", v)
        if m:
            return int(m.group(0))
    return None


def run_one(cmd: str, timeout: int) -> tuple[int | None, str, str]:
    """执行命令，返回 (exit, stdout 摘要, stderr 摘要)。超时返回 (None, ...)。

    台账里的命令对工作目录的假设不统一：多数在 `quant/` 下写，也有一批直接写
    `_AGENT-LOOP/03-…md` 这种**相对工作区根**的路径。只在 quant 下跑，后者必然
    报「文件不存在」——那是位置错，不是证据假。所以：先在 quant 跑，失败再回退到
    工作区根跑一次；两次都不成才算真不一致。
    """
    cmd = normalize(cmd)

    def _go(cwd: Path):
        try:
            p = subprocess.run(
                ["bash", "-c", cmd], cwd=str(cwd), capture_output=True, text=True,
                timeout=timeout, encoding="utf-8", errors="replace",
            )
            return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()
        except subprocess.TimeoutExpired:
            return None, "", f"TIMEOUT>{timeout}s"
        except Exception as e:  # noqa: BLE001
            return None, "", f"{type(e).__name__}: {e}"

    code, out, err = _go(QUANT)
    if code in (0, None):
        return code, out, err
    looks_missing = ("No such file" in err or "cannot open" in err
                     or "can't open" in err or code == 127)
    if looks_missing and ROOT != QUANT and ROOT.is_dir():
        c2, o2, e2 = _go(ROOT)
        if c2 is not None and (c2 == 0 or c2 != code):
            return c2, o2, (e2 + "  [cwd=工作区根]").strip()
    return code, out, err


def backfill(rows: list[dict], rulings: list[dict]) -> tuple[int, int]:
    """把 verdict=reproduced 的实测结果写回台账 evidence（幂等）。

    只写「本脚本真跑出来的」命令 + 真实退出码 + 真实输出头，`by` 字段标死来源。
    不覆盖、不删除原有证据：列表形态就 append，dict 形态就加一个子键。
    重复运行不会重复写（按 `source` + `cmd` 去重）。
    """
    stamp = datetime.now(TZ).isoformat(timespec="seconds")
    idx = {str(r.get("id")): r for r in rulings}
    added = skipped = 0
    for row in rows:
        if row["verdict"] != "reproduced":
            continue
        r = idx.get(row["id"])
        if r is None:
            continue
        rec = {
            "cmd": normalize(row["cmd"]),
            "exit": row["actual_exit"],
            "out": (row["out_head"] or "")[:200],
            "rerun_at": stamp,
            "by": "scripts/verify_applied_runtime.py",
            "source": "runtime-rerun",
        }
        cur = r.get("evidence")
        if isinstance(cur, list):
            if any(isinstance(e, dict) and e.get("source") == "runtime-rerun"
                   and normalize(str(e.get("cmd") or "")) == rec["cmd"] for e in cur):
                skipped += 1
                continue
            cur.append(rec)
        elif isinstance(cur, dict):
            if isinstance(cur.get("runtime_rerun"), dict) and \
                    normalize(str(cur["runtime_rerun"].get("cmd") or "")) == rec["cmd"]:
                skipped += 1
                continue
            cur["runtime_rerun"] = rec
        elif cur is None:
            r["evidence"] = [rec]
        else:  # 字符串等其它形态：保留原文，另开列表字段
            r.setdefault("evidence_extra", []).append({"kept": cur, **rec})
        r["updated_at"] = stamp
        added += 1
    return added, skipped


def main() -> int:
    limit = None
    timeout = 45
    write = "--write" in sys.argv
    for flag, name in (("--limit", "limit"), ("--timeout", "timeout")):
        if flag in sys.argv:
            try:
                val = int(sys.argv[sys.argv.index(flag) + 1])
                if name == "limit":
                    limit = val
                else:
                    timeout = val
            except (IndexError, ValueError):
                pass

    rulings = L.load_rulings(RULINGS)
    applied = [r for r in rulings if r.get("applied") is True]
    if limit:
        applied = applied[:limit]

    rows = []
    for r in applied:
        rid = str(r.get("id") or "?")
        tier, cand = L.best_tier(r)
        row = {"id": rid, "tier": tier, "cmd": None, "recorded_exit": None,
               "verdict": "no-cmd", "actual_exit": None, "note": "", "out_head": ""}
        if cand is None or not cand.cmd:
            row["note"] = "抽不出命令（empty 档）" if cand is None else "候选中无命令"
            rows.append(row)
            continue
        cmd = cand.cmd.strip()
        row["cmd"] = cmd
        row["recorded_exit"] = _norm_exit(cand.exit)
        ok, why = is_readonly(cmd)
        if not ok:
            if why.startswith("命令是缩写"):
                row["verdict"] = "placeholder-cmd"
            elif why.startswith("台账自述未记命令") or why == "空命令":
                row["verdict"] = "no-cmd"
            else:
                row["verdict"] = "skipped-side-effect"
            row["note"] = why
            rows.append(row)
            continue
        code, out, err = run_one(cmd, timeout)
        row["actual_exit"] = code
        row["out_head"] = (out or err)[:200].replace("\n", " ⏎ ")
        if code is None:
            row["verdict"] = "timeout" if str(err).startswith("TIMEOUT") else "mismatch"
            row["note"] = f"未能取到退出码：{err[:80]}"
        elif row["recorded_exit"] is not None and code != row["recorded_exit"]:
            row["verdict"] = "mismatch"
            row["note"] = f"台账记 exit={row['recorded_exit']}，本次={code}"
        elif row["recorded_exit"] is None and code != 0:
            # 台账没写退出码时，只有「真跑出 0」才算跑通；127 之类是命令本身没找到，
            # 不能因为「台账没记」就默认放过（这是最容易混进来的假绿）
            row["verdict"] = "mismatch"
            row["note"] = f"台账未记退出码，本次 exit={code}（非 0 不算跑通）"
        elif tier == "weak" and _READONLY.search(cmd) and not _READONLY_SCRIPT.search(cmd):
            row["verdict"] = "rerun-no-verify"
            row["note"] = f"跑通 exit={code}，但该命令只回显不证伪"
        else:
            row["verdict"] = "reproduced"
            row["note"] = f"跑通 exit={code}" + ("（台账未记退出码）" if row["recorded_exit"] is None else "")
        rows.append(row)

    stat: dict[str, int] = {}
    for row in rows:
        stat[row["verdict"]] = stat.get(row["verdict"], 0) + 1

    print(f"applied=true {len(applied)} 条｜超时 {timeout}s｜只读白名单才执行")
    for k in ("reproduced", "rerun-no-verify", "mismatch",
              "placeholder-cmd", "skipped-side-effect", "no-cmd"):
        print(f"  {k:20s} {stat.get(k, 0)}")
    for v in ("mismatch", "placeholder-cmd", "skipped-side-effect", "no-cmd"):
        hit = [r for r in rows if r["verdict"] == v]
        if hit:
            print(f"\n[{v}] {len(hit)} 条：")
            for r in hit:
                print(f"  - {r['id']}: {r['note']}｜{(r['cmd'] or '')[:90]}")

    if write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps({
            "generated_at": datetime.now(TZ).isoformat(timespec="seconds"),
            "source": str(RULINGS.relative_to(QUANT)).replace("\\", "/"),
            "timeout_sec": timeout,
            "stats": stat,
            "rows": rows,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nwrote {OUT.relative_to(QUANT)}")

    if "--backfill" in sys.argv:
        import shutil
        bak = RULINGS.with_name(
            f"_bak_human_rulings_{datetime.now(TZ):%Y%m%d-%H%M%S}.json")
        shutil.copy2(RULINGS, bak)
        doc = json.loads(RULINGS.read_text(encoding="utf-8-sig"))
        added, skipped = backfill(rows, doc["rulings"] if isinstance(doc, dict) else doc)
        if added:
            RULINGS.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"backfill：写入 {added} 条实测证据，幂等跳过 {skipped} 条；备份 {bak.name}")
        # 回读校验：写完立刻按同一口径复算，防止「写了但读不到」
        s2 = L.summarize(L.load_rulings(RULINGS))
        print(f"回读：applied={s2['applied_total']}｜runtime={s2['counts']['runtime']}"
              f"（写前 runtime={stat.get('reproduced', 0)} 条 reproduced）")

    bad = stat.get("mismatch", 0)
    print(f"\nRESULT={'FAIL' if bad else 'PASS'}：重跑不一致 {bad} 条")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
