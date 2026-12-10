# coding: utf-8
"""一条命令验证 B（W3）+ C（W4）全部自检。**任何 agent 接手先跑这个。**

    python -m _selftest_all

为什么要有它
--------------------------------------------------------------------------
执行方会换（WorkBuddy agent → dsh → 新的 agent）。新 agent 进场时唯一需要相信的
东西不是上一任的汇报，而是"我自己跑一遍，全绿"。所以自检入口必须：

1. **一个命令**跑完，不需要读文档才知道怎么跑
2. **不以退出码 0 掩盖失败**：任一组有 FAIL 就整体返回非 0
3. 打印**组名 + 通过比**，让人一眼看出是哪一层坏了
4. 末尾给一份"分组清单"，说明每组防的是什么失效

不含真实 kh 调用：kh 需要本机行情库且单次几十秒，不适合每次改代码都跑。
kh 相关的接缝（锁、stdout 解析、CSV 三个坑）在 `b.verify.run_kh` 里用合成数据验，
整链在 `b._e2e_w3` 里用假 kh 验。
"""
from __future__ import annotations

import importlib
import sys
import traceback

# (模块, 组名, 这一组防的失效)
GROUPS: list[tuple[str, str, str]] = [
    ("b.lib.normalize", "W3 归一化", "全角/半角、BOM、行尾、乱换行导致同一公式算出两个 hash"),
    ("b.parser.strip", "W3 剥离 7 步", "画图行漏剥导致解析崩；step7 日志行号记错导致审计失效"),
    ("b.parser.tokenize", "W3 词法/语法", "AST 建错 → 后面所有判断都建在错的地基上"),
    ("b.parser.funcs", "W3 白名单函数", "SMA≠MA、STD 的 ddof 用反这类**静默**数值错误"),
    ("b.verify.compare", "W3 对拍", "长期空仓骗出 99.8% 一致率；分母口径用错"),
    ("b.verify.run_kh", "W3 kh 调用", "kh 三个坑（-q 刷屏 / BOM / positions 列）；锁被抢仍强跑"),
    ("b.check_pkg", "W3 包校验", "换执行方后口径漂移；自己抄自己的数当验收"),
    ("b.translate.emit_kh", "W3 翻译", "公式→策略源码的语义偏移；用 MyTT 的 STD 静默差 √(N/(N-1))"),
    ("b._e2e_w3", "W3 端到端", "各层单独对但接缝错：字段名、列名、时间戳精度、包内文件名"),
    ("c.slots.schema", "W4 槽位契约", "同一句话被两个 agent 抽成两套槽位；描述性语言混进 config"),
    ("c.slots.gap", "W4 缺口识别", "一次抛 8 个问题；无限追问；有买没卖没被拦"),
    ("c.render.render", "W4 渲染", "渲染不可复现；代码行追不回用户原话（Q8）；买卖同日双触发（Q12）"),
    ("c.build", "W4 落盘与包校验", "CRLF 静默改写导致跨平台 sha 不一致；换执行方后包口径漂移；执行方自签 REVIEWED"),
]


def main() -> int:
    print("=" * 78)
    print("B(W3) + C(W4) 全量自检")
    print("=" * 78)
    rows: list[tuple[str, str, int, int, str]] = []
    total_ok = total_all = 0
    failed_groups: list[str] = []

    for mod, label, guards in GROUPS:
        try:
            m = importlib.import_module(mod)
            if mod == "b._e2e_w3":
                # e2e 走 main()，它自己是断言式自测
                import io
                from contextlib import redirect_stdout
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = m.main()
                out = buf.getvalue()
                # 按**行首**统计：断言名字里可能含 "FAIL" 字样（如「篡改后应判 FAIL」），
                # 用 substring 数法会把一条 PASS 记成 FAIL。
                lines = [ln for ln in out.splitlines()
                         if ln.startswith("PASS ") or ln.startswith("FAIL ")]
                n_pass = sum(1 for ln in lines if ln.startswith("PASS "))
                n_all = len(lines)
                rows.append((label, "PASS" if rc == 0 else "FAIL", n_pass, n_all, guards))
                if rc != 0:
                    failed_groups.append(label)
                total_ok += n_pass
                total_all += max(n_all, n_pass)
                continue

            res = m._selftest()
            n_pass = sum(1 for r in res if r[1])
            n_all = len(res)
            ok = n_pass == n_all
            rows.append((label, "PASS" if ok else "FAIL", n_pass, n_all, guards))
            if not ok:
                failed_groups.append(label)
                for name, good, detail in res:
                    if not good:
                        print(f"  [FAIL] {label} :: {name}  {detail}")
            total_ok += n_pass
            total_all += n_all
        except Exception:  # noqa: BLE001
            rows.append((label, "ERROR", 0, 0, guards))
            failed_groups.append(label)
            print(f"  [ERROR] {label} ({mod})")
            traceback.print_exc()

    print()
    width = max(len(r[0]) for r in rows) + 2
    print(f"{'组':<{width}}{'结果':<7}{'通过':>8}   防的失效")
    print("-" * 78)
    for label, verdict, p, a, guards in rows:
        print(f"{label:<{width}}{verdict:<7}{p:>4}/{a:<4} {guards[:34]}")
    print("-" * 78)
    print(f"合计 {total_ok}/{total_all}")

    if failed_groups:
        print(f"\n失败组：{failed_groups}")
        return 1
    print("\n全部通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
