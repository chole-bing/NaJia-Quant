"""探针公共设施（v2.8.14 · 治「自我发掘能力弱」）。

为什么要有探针
--------------
第 内部轮次之前的闸门 G01–G19 检查的全是**账本内部自洽**：issue 编号有没有换、result 里
closed 字段在不在、报告是不是从 json 重生成。它们一条都不问「产品本身是否可用」。
结果是：模拟账户现金 −203,465 元、持仓 −800 份、对外汇总文件却写 cash=61,688 且
negative_positions={} —— 连续 20 多轮无人告警，直到人肉去查 e.db 才发现。

探针的定义
----------
一条探针 = 一个可独立运行的黑盒检查，**只认事实，不认声明**：
  · 事实 = 从真源（e.db / parquet / 源文件）现场算出来的数
  · 声明 = 任何 json/yaml/报告里写的数
  探针的职责就是把两者对撞，不一致就红。

退出码三态（**这是硬规矩**）
  0 = GREEN   真通过，有证据
  1 = RED     真问题，已定位到具体记录/文件/字段
  2 = BLOCKED 缺数据/无法判定。**BLOCKED 绝不许当绿**，它和 RED 一样会挡住里程碑。

禁止事项
  · 不许把「文件存在」当通过
  · 不许把「某函数返回 True」当通过——必须贴出被比对的双方数值
  · 不许在缺数据时静默给 0
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

GREEN, RED, BLOCKED = 0, 1, 2

# quant/ 根目录：本文件在 quant/scripts/probes/_common.py
QUANT = Path(__file__).resolve().parents[2]


def e_db() -> Path:
    """真源库路径。允许 `NAJIA_E_DB` 覆盖，**只为控制组**（在副本上验红/验 BLOCKED，
    不碰生产库）。生产运行不要设这个变量。
    """
    import os
    override = os.environ.get("NAJIA_E_DB")
    return Path(override) if override else (QUANT / "e" / "e.db")


def emit(probe: str, verdict: int, title: str, *, fact: str, expect: str,
         actual: str, source: str, repro: str, impact: str,
         facts: dict | None = None) -> int:
    """打印一条探针结论并返回退出码。

    fact    从真源现场算出来的事实（必须带数字）
    expect  期望值/判据（可检验）
    actual  实际值
    source  真源位置（文件路径 / SQL / 表名），让别人能复核
    repro   别人能原样复跑的命令
    impact  这条红了会怎样（落到钱或能不能用）
    facts   结构化数字（内部编号 新增）。看板要显示"超期 N 个交易日"这类数时**必须读这里**，
            不许去 fact 那句中文里正则抠数字——regEx 抠中文就是等着下次改文案就静默失效。
    """
    payload = {
        "probe": probe,
        "verdict": {GREEN: "GREEN", RED: "RED", BLOCKED: "BLOCKED"}[verdict],
        "title": title,
        "fact": fact,
        "expect": expect,
        "actual": actual,
        "source": source,
        "repro": repro,
        "impact": impact,
    }
    if facts:
        payload["facts"] = facts
    print(json.dumps(payload, ensure_ascii=False, indent=1))
    return verdict


def blocked(probe: str, title: str, *, why: str, source: str, repro: str,
            impact: str) -> int:
    """缺数据时统一走这里，保证 BLOCKED 不会被当成通过。"""
    return emit(probe, BLOCKED, title, fact=f"无法判定：{why}", expect="数据可得",
                actual="数据缺失", source=source, repro=repro, impact=impact)


def sim_trades(filled_only: bool = True):
    """从 e/e.db 只读拉 sim 账户成交，按 (trade_date, trade_id) 排序。

    `filled_only=True`（默认）只取 `status='filled'` —— 真成交。
    依据 内部编号 01 / 内部编号：台账里 151 笔是**风控该拦却没拦**的单，它们不是成交，
    把它们当成交回放就会算出「现金 −20 万、持仓 −800 份」这种穿仓假象。

    `status` 列不存在时**抛异常，不许猜**：老库里分不清真单与废单，
    这时候任何「全当成交」或「全当废单」的回放都是编数字。
    """
    import sqlite3
    db = e_db()
    if not db.is_file():
        raise FileNotFoundError(f"找不到 {db}")
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(trades)")}
        if filled_only:
            if "status" not in cols:
                raise RuntimeError(
                    "e/e.db 的 trades 表没有 status 列，无法区分真成交与被风控拦掉的单。"
                    "先跑 scripts/apply_suppression.py --write 落库，再跑探针。")
            where = "account='sim' and status='filled'"
        else:
            where = "account='sim'"
        rows = con.execute(
            "select trade_id, trade_date, symbol, side, qty, price, amount, fee "
            f"from trades where {where} order by trade_date, trade_id"
        ).fetchall()
    finally:
        con.close()
    return rows


def sim_suppressed_count() -> int:
    """台账里被风控拦掉的 sim 单数（用于把「回放了几笔、扔了几笔」写进 fact）。"""
    import sqlite3
    db = e_db()
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(trades)")}
        if "status" not in cols:
            return -1
        return con.execute(
            "select count(*) from trades where account='sim' and status='suppressed'"
        ).fetchone()[0]
    finally:
        con.close()


def principal() -> float:
    """本金取唯一真源 accept/params.yaml 的 chain.total_asset，不写死。"""
    import yaml
    doc = yaml.safe_load((QUANT / "accept" / "params.yaml").read_text(encoding="utf-8"))
    for row in doc.get("params") or []:
        if row.get("path") == "chain.total_asset":
            return float(row["value"])
    raise RuntimeError("accept/params.yaml 缺少 chain.total_asset")


def _main_guard():
    """让探针被 import 时不执行。"""
    return __name__ == "__main__"


if __name__ == "__main__":
    print(json.dumps({"probe": "_common", "verdict": "GREEN",
                      "title": "公共设施自检", "fact": f"QUANT={QUANT}",
                      "expect": "路径存在", "actual": str(QUANT.is_dir()),
                      "source": __file__, "repro": "python scripts/probes/_common.py",
                      "impact": "无"}, ensure_ascii=False, indent=1))
    sys.exit(GREEN)
