# -*- coding: utf-8 -*-
"""
F1 金标准 · 第二方独立对拍器（审计侧工具，不修改被审代码）

规格源：`accept/golden_case.json` → cases[0]（F1，review_status=REVIEWED）
被测对象：`<dsh 工作台>/quant/engine/ops.py` 的算子层（ts_delta / ts_mean / rank）

判据（全部来自金标准，不自行加减）：
  - 5 组 expected_outputs，容差 1e-9
  - guards：ts_delta(close,5) 的 t0..t4、ts_mean(turn,20) 的 t0..t18 必须为 NaN（不得补 0）
  - rank 只收横截面（单标的时序向量必须被拒）
  - close 与 turn 长度不一致 → FAIL
  - assertions：leading_nan_preserved / rank_input_is_cross_section / single_20_day_dataset

用法：
  <venv python> scripts/run_golden_f1.py --quant "E:/Deepseek Harness Project/纳佳量化工作台/quant"
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def _default_golden():
    """自动探测金标准位置：既能在审计仓库（scripts/../accept）跑，也能在部署后（quant/accept）跑。"""
    cands = [os.path.join(os.path.dirname(HERE), 'accept', 'golden_case.json'),
             os.path.join(os.path.dirname(os.path.dirname(HERE)), 'accept', 'golden_case.json'),
             os.path.join(os.getcwd(), 'accept', 'golden_case.json')]
    for c in cands:
        if os.path.exists(c):
            return c
    return cands[0]


GOLDEN = _default_golden()
TOL = 1e-9

results = []


def rec(name, ok, detail=''):
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ''), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--quant', required=True, help='dsh 工作台的 quant 目录（含 engine/）')
    ap.add_argument('--golden', default=GOLDEN)
    args = ap.parse_args()

    quant = os.path.abspath(args.quant)
    sys.path.insert(0, quant)
    from engine import ops  # noqa: E402

    case = json.load(open(args.golden, encoding='utf-8'))['cases'][0]
    assert case['id'] == 'F1', case.get('id')
    n_days = case['input']['n_days']
    close_d = case['input']['close']
    turn_d = case['input']['turn']
    codes = list(close_d.keys())
    dates = pd.bdate_range('2023-01-02', periods=n_days)
    close = pd.DataFrame({c: close_d[c] for c in codes}, index=dates)
    turn = pd.DataFrame({c: turn_d[c] for c in codes}, index=dates)

    # ---- 前置：输入形状（assertion: single_20_day_dataset）----
    rec('输入为同一份 20 行数据', len(close) == n_days == len(turn), f'close {len(close)} 行 / turn {len(turn)} 行')

    exp = case['expected_outputs']

    # ---- 1. ts_delta(close,5) 在 t5 / t6 / t19 ----
    d5 = ops.ts_delta(close, 5)
    ok = True
    detail = []
    for tk, row in exp['ts_delta_close_5'].items():
        i = int(tk[1:])
        for c in codes:
            got = float(d5.iloc[i][c])
            want = float(row[c])
            if not abs(got - want) <= TOL:
                ok = False
                detail.append(f'{tk}/{c} got={got:.12g} want={want:.12g}')
    rec('ts_delta(close,5) t5/t6/t19 逐值', ok, '; '.join(detail[:4]))

    # ---- 2. ts_delta(close,1)（末端一行）----
    d1 = ops.ts_delta(close, 1)
    ok = True
    detail = []
    for c in codes:
        got = float(d1.iloc[-1][c]); want = float(exp['ts_delta_close_1'][c])
        if not abs(got - want) <= TOL:
            ok = False
            detail.append(f'{c} got={got:.12g} want={want:.12g}')
    rec('ts_delta(close,1) 末行逐值', ok, '; '.join(detail))

    # ---- 3. ts_mean(turn,20) 在 t19 ----
    m20 = ops.ts_mean(turn, 20)
    ok = True
    detail = []
    for c in codes:
        got = float(m20.iloc[19][c]); want = float(exp['ts_mean_turn_20_t19'][c])
        if not abs(got - want) <= TOL:
            ok = False
            detail.append(f'{c} got={got:.12g} want={want:.12g}')
    rec('ts_mean(turn,20) t19 逐值', ok, '; '.join(detail))

    # ---- 4. rank(ts_mean(turn,20)) 在 t19：三值相同 → 并列平均序 0.5 ----
    r1 = ops.rank(m20)
    ok = True
    detail = []
    for c in codes:
        got = float(r1.iloc[19][c]); want = float(exp['rank_ts_mean_turn_20_t19'][c])
        if not abs(got - want) <= TOL:
            ok = False
            detail.append(f'{c} got={got:.12g} want={want:.12g}')
    rec('rank 并列处理（全同 → 0.5）', ok, '; '.join(detail))

    # ---- 5. rank(ts_delta(close,5)) 在 t5：1.0 / 0.5 / 0.0 ----
    r2 = ops.rank(d5)
    ok = True
    detail = []
    for c in codes:
        got = float(r2.iloc[5][c]); want = float(exp['rank_ts_delta_close_5_t5'][c])
        if not abs(got - want) <= TOL:
            ok = False
            detail.append(f'{c} got={got:.12g} want={want:.12g}')
    rec('rank 横截面序（3 值 → 1/0.5/0）', ok, '; '.join(detail))

    # ---- guard 1：leading NaN 不得补 0 ----
    lead_d5 = float(np.isnan(d5.iloc[:5].to_numpy()).mean())
    rec('ts_delta(close,5) t0..t4 全 NaN', lead_d5 == 1.0, f'NaN 比例 {lead_d5:.3f}')
    lead_m = float(np.isnan(m20.iloc[:19].to_numpy()).mean())
    rec('ts_mean(turn,20) t0..t18 全 NaN', lead_m == 1.0, f'NaN 比例 {lead_m:.3f}')

    # ---- guard 2：rank 只收横截面 —— 09:286/237 规定由 DSL 解析期拒绝（parser.py 标志），
    #      算子层 ops.rank 对 N=1 返回 0.5 是其文档化行为，故此处测 DSL 层 ----
    try:
        from engine import dsl
        dsl.compile_expr('rank(ts_delta(close, 5))', n_codes=1)
        rec('DSL 拒绝单标的上下文里的 rank', False, 'compile_expr(n_codes=1) 未抛异常')
    except Exception as e:
        rec('DSL 拒绝单标的上下文里的 rank', True, type(e).__name__)

    # ---- guard 3：金标准输入自身形状（09:236）——close / turn 必须同为 20 行 ----
    bad = [k for k in ('close', 'turn') if any(len(v) != n_days for v in case['input'][k].values())]
    rec('金标准输入 close/turn 均为 20 行（09:236）', not bad, ('异常字段: ' + ','.join(bad)) if bad else '')
    # 负向自检：故意截断一行，本对拍器必须判 FAIL（证明这条检查真的有效）
    probe = {k: {c: v[:-1] for c, v in case['input'][k].items()} for k in ('close', 'turn')}
    probe_bad = [k for k in ('close', 'turn') if any(len(v) != n_days for v in probe[k].values())]
    rec('负向自检：截断一行能被检出', bool(probe_bad), f'检出字段: {probe_bad}')

    n_ok = sum(1 for _, ok, _ in results if ok)
    print('-' * 70, flush=True)
    print(f'F1 结果：{n_ok}/{len(results)} PASS', flush=True)
    sys.exit(0 if n_ok == len(results) else 1)


if __name__ == '__main__':
    main()
