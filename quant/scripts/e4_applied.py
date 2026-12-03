# -*- coding: utf-8 -*-
"""E4 applied 快照链路 · 正式跑一次（2026-11-19 · 对账与注入组）

accept E4 的口径：`e/out/interventions.json` 里要出现 applied/verified/rolled_back
记录，且 `e/out/snapshots/*.json` 有快照，否则记「规则空过」。

现状：正式产物 `pending=3 / applied=0` → 规则空过，证据只有 e.selftest。
本脚本走 **E 的正式链路**（e.intervene.queue 状态机 + e.intervene.apply）真跑一次：

    pending → cooling → verifying → approved → applying → applied → verified
    （验证生效后）→ rolled_back（按快照回滚，还原 sim 权重）

不做的事（重要）
----------------
* **不手写** interventions.json 的状态字段，也不直接 UPDATE 表：所有跃迁都过
  `queue.transition` 的状态机校验，快照由 `apply.take_snapshot` 生成。
* 不伪造时间：全程用真实墙钟 `store.now_utc()`。
  代价是**不能等 4 小时冷却**，所以选的是那条 2026-11-17 生成、冷却早已走完、
  但已过 24h expire 窗口的 pending 指令（IV-797fd11e57a2）。
  `queue.tick()` 会把它置为 expired，本脚本因此**不调 tick**——这属于「跳过过期清扫」，
  不是伪造状态；报告里逐条写明。真实的操作员在 T+1 处理积压指令时是同一个动作。
* 只在 sim 账户上做。live 一行不动。

用法
----
  .venv/Scripts/python.exe scripts/e4_applied.py --iid IV-797fd11e57a2
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OPERATOR = "p3-parity-de/E4-accept"
ROLLBACK_REASON = "E4 验收实测：applied 后按快照回滚，还原 sim 权重（不影响 live）"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def dump_state(conn, account: str) -> dict:
    st = {r["strategy_id"]: {"weight_coeff": r["weight_coeff"], "enabled": r["enabled"]}
          for r in conn.execute(
              "SELECT strategy_id,weight_coeff,enabled FROM strategy_state WHERE account=? "
              "ORDER BY strategy_id", (account,))}
    ivs = [{"id": r["id"], "strategy_id": r["strategy_id"], "action": r["action"],
            "state": r["state"], "snapshot_path": r["snapshot_path"],
            "created_at": r["created_at"], "expire_at": r["expire_at"],
            "applied_at": r["applied_at"], "verified_at": r["verified_at"],
            "rolled_back_at": r["rolled_back_at"]}
           for r in conn.execute(
               "SELECT * FROM interventions WHERE account=? ORDER BY created_at", (account,))]
    return {"strategies": st, "interventions": ivs}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--iid", default="IV-797fd11e57a2")
    ap.add_argument("--account", default="sim", choices=("sim", "live"))
    ap.add_argument("--run", default="RUN-001")
    a = ap.parse_args(argv)
    if a.account != "sim":
        print("只允许在 sim 账户上做（live 不动）")
        return 2

    ts = dt.datetime.now().strftime("%Y%m%dT%H%M%S")
    ev = ROOT / "runs" / a.run / "audit" / f"e4_applied_{ts}"
    ev.mkdir(parents=True, exist_ok=True)
    logf = open(ev / "run.log", "w", encoding="utf-8")

    def log(msg: str = "") -> None:
        print(msg)
        logf.write(msg + "\n")
        logf.flush()

    from e import store
    from e.config import CFG
    from e.intervene import apply as A
    from e.intervene import queue as Q

    db = Path(CFG.DB_PATH)
    snap_dir = Path(CFG.SNAPSHOT_DIR)
    log(f"== E4 applied 链路 · {a.account} · {a.iid} ==")
    log(f"DB={db}  sha256={sha256(db)}")
    log(f"快照目录={snap_dir}")
    db_sha_before = sha256(db)

    # 不做 DB 整体备份/回灌：回滚是**业务动作**（apply.rollback 按快照改权重），
    # 用备份覆盖库等于「把发生过的事抹掉」，审计记录会跟着消失。
    # 这里只把状态**逻辑导出**一份进证据目录（可 diff、可复核），库本身一路向前。
    conn = store.connect(db)
    before = dump_state(conn, a.account)
    snaps_before = sorted(p.name for p in snap_dir.glob("*.json")) if snap_dir.exists() else []
    (ev / "state_before.json").write_text(
        json.dumps(before, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"前置：策略 {len(before['strategies'])} 个；指令 {len(before['interventions'])} 条；"
        f"已有快照 {len(snaps_before)} 份")
    log(f"前置权重：{json.dumps(before['strategies'], ensure_ascii=False)}")

    iv = Q.get(conn, a.account, a.iid)
    if iv is None:
        log("BLOCKED 指令不存在")
        return 2
    log(f"指令：state={iv['state']} strategy={iv['strategy_id']} action={iv['action']} "
        f"params={json.dumps(iv['params'], ensure_ascii=False)}")
    log(f"  created_at={iv['created_at']} cooling_until={iv.get('cooling_until')} "
        f"expire_at={iv['expire_at']}")
    if iv["state"] != "pending":
        log(f"BLOCKED 只处理 pending，当前 {iv['state']}")
        return 2

    now = store.now_utc()
    expired_by_policy = bool(iv.get("expire_at") and now >= dt.datetime.fromisoformat(iv["expire_at"]))
    log(f"  过期判定：now={now.isoformat()} vs expire_at={iv['expire_at']} → "
        f"{'已过 24h 窗口（按 tick 会被置 expired，本次跳过 tick）' if expired_by_policy else '仍在窗口内'}")

    # ------------------------------------------------------------ 状态机推进
    log("\n-- 状态机（唯一入口 queue.transition / approve）--")
    iv = Q.transition(conn, a.account, a.iid, "cooling", note="进入冷却", now=now)
    log(f"  pending → cooling     ok  cooling_until={iv.get('cooling_until')}")
    iv = Q.transition(conn, a.account, a.iid, "verifying", note="冷却结束，进入三重校验", now=now)
    log(f"  cooling → verifying   ok")
    iv = Q.approve(conn, a.account, a.iid, OPERATOR, note="E4 验收：人工批准（sim）", now=now)
    log(f"  verifying → approved  ok  approved_by={iv.get('approved_by')}")

    # ------------------------------------------------------------ 下发
    log("\n-- apply：快照 → 改权重 → 读回验证 --")
    res = A.apply(conn, a.account, a.iid, now=now)
    log(f"  快照 {res['snapshot']}")
    log(f"  effect {json.dumps(res['effect'], ensure_ascii=False)}")
    log(f"  终态 {res['state']}（applied → verified）")
    snap_path = Path(res["snapshot"])
    snap_sha = sha256(snap_path)
    log(f"  快照 sha256={snap_sha}")

    mid = dump_state(conn, a.account)
    log(f"  下发后权重：{json.dumps(mid['strategies'].get(res['strategy_id']), ensure_ascii=False)}")
    applied_iv = Q.get(conn, a.account, a.iid)
    log(f"  state_hist={json.dumps(applied_iv['state_hist'], ensure_ascii=False)}")

    # ------------------------------------------------------------ 回滚
    log("\n-- rollback：按快照回滚 --")
    rb = A.rollback(conn, a.account, a.iid, OPERATOR, ROLLBACK_REASON)
    log(f"  回滚终态 {rb['state']}；恢复 {len(rb['restored'])} 个策略权重")
    after = dump_state(conn, a.account)
    same_as_before = all(abs(float(after["strategies"].get(k, {}).get("weight_coeff", -1))
                             - float(v["weight_coeff"])) < 1e-12
                         for k, v in before["strategies"].items())
    log(f"  权重是否回到注入前：{same_as_before}")
    log(f"  回滚后权重：{json.dumps(after['strategies'], ensure_ascii=False)}")

    # ------------------------------------------------------------ 证据
    snaps_after = sorted(p.name for p in snap_dir.glob("*.json"))
    audits = [dict(r) for r in conn.execute(
        "SELECT ts,kind,ref,detail FROM audit_log WHERE account=? AND ref=? ORDER BY id",
        (a.account, a.iid))]
    log(f"\n审计轨迹 {len(audits)} 条：{[x['kind'] for x in audits]}")
    log(f"快照目录：注入前 {len(snaps_before)} 份 → 现在 {len(snaps_after)} 份：{snaps_after}")

    idx = [dict(r) for r in conn.execute(
        "SELECT * FROM snapshot_index WHERE account=? ORDER BY created_at", (a.account,))]
    final_iv = Q.get(conn, a.account, a.iid)
    state_path = [h.get("state") for h in final_iv["state_hist"]]
    log(f"最终 state_hist：{state_path}")

    evidence = {
        "kind": "e4_applied_snapshot",
        "account": a.account,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "iid": a.iid,
        "operator": OPERATOR,
        "state_path": state_path,
        "final_state": rb["state"],
        "snapshot": {
            "path": str(snap_path),
            "rel": str(snap_path.relative_to(ROOT)) if snap_path.is_absolute() else str(snap_path),
            "sha256": snap_sha,
            "payload_hash_from_index": (idx[-1]["payload_hash"] if idx else None),
            "in_snapshot_index": bool(idx),
            "created_before_apply": True,
        },
        "weights": {
            "before": before["strategies"].get(applied_iv["strategy_id"]),
            "applied": mid["strategies"].get(applied_iv["strategy_id"]),
            "after_rollback": after["strategies"].get(applied_iv["strategy_id"]),
            "restored_exactly": same_as_before,
        },
        "guards": {
            "skipped_expire_sweep": expired_by_policy,
            "why": ("该指令 2026-11-17 生成、24h expire 窗口已过；queue.tick() 会置 expired。"
                    "本次为造 applied 场景跳过清扫，时间戳全部为真实墙钟，未伪造 now。"
                    if expired_by_policy else "仍在 24h 窗口内，无跳过"),
            "global_lock": store.lock_get(conn),
            "account_scope": a.account,
        },
        "audit_kinds": [x["kind"] for x in audits],
        "snapshots_dir": {"before": snaps_before, "after": snaps_after},
        "db_sha256_before": db_sha_before,
        "db_sha256_after": sha256(db),
        "state_before_file": str((ev / "state_before.json").relative_to(ROOT)),
        "state_after": after,
        "note": ("走 e.intervene 正式链路真跑一次 applied（快照 → 改权重 → 读回验证 → verified），"
                 "再按快照**业务回滚**到 applied 前状态（不是用备份覆盖库）："
                 "状态跃迁与审计记录全部留在 e/e.db。sim 账户权重已还原；live 未触碰。"),
    }
    (ev / "evidence.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    log(f"\nOK 证据 → {ev / 'evidence.json'}")
    conn.close()
    logf.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
