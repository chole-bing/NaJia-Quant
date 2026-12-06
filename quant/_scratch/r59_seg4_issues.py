# -*- coding: utf-8 -*-
"""r59-seg4：写回 issues_59（R59-PREEXISTING-REDS-2 闭环 + 新立 R59-TRIM-DEAD-PATH）。"""
import json

P = 'state/loop/issues_59.json'
d = json.load(open(P, encoding='utf-8-sig'))
iss = d if isinstance(d, list) else d.get('issues')
hit = False
for i in iss:
    if i.get('id') == 'R59-PREEXISTING-REDS-2':
        hit = True
        i['status'] = 'closed_by_dev'
        i['resolved_in'] = 'r59-seg4'
        i['resolution'] = {
            '① verify_throttle_wiring 夹具化':
                '根因不是接线 bug，是判据过期：HR-117（老板 2026-12-04）把 chain.max_industry_pos '
                '0.40→1.0 不启用，总敞口门移交 full_exposure_base×λ + max_total_pos 双门；旧脚本硬编码 '
                'DOOR=0.40 是 HR-117 前旧口径。重写为固定夹具（池/F/E/Watch/持仓 monkeypatch 钉死，'
                '4 票 sh510010 等，F=0.9），门改现算 base×λ，单票断言 base×λ÷N×F；反例语义保留在闸门函数'
                '直调层（放行/削减/拒单三态 + reject 机械差异），配置 sha 前后一致断言保留。'
                '实测 exit=0（备份 _bak_throttle_wiring_220344.py，A/B：旧码 exit=1）',
            '② d/test_guard.py':
                'seg3「缺测试集」是误诊：data/_test/etf_daily_test.parquet 自 11-16 即存在（819295 行）；'
                'exit=2 是设计内默认拒绝（负控制）。本轮走登记制 unlock→read→lock 三步正控制：'
                'unlock_id=u-20261206T221542，read_test_parquet 读 819295 行 exit=0，'
                '两份日志 authorized=true 留痕，锁已复位（unlock_count 1/1）',
            '新发现':
                'R59-TRIM-DEAD-PATH（minor）：h=1.0 且 t_low=0.26>λ/N=0.2125 → 准入票全部顶单票上限，'
                'N×λ/N=λ 恰好填满门，trim 部分放行在 run_day 端到端结构不可达；已在守卫脚本固化事实陈述',
        }
        i['evidence'] = (i.get('evidence') or []) + [
            '.venv/Scripts/python.exe scripts/verify_throttle_wiring.py → [PASS] exit=0'
            '（夹具 4 票 / L3 76.50% / L2 58.50% / L1 45.00% / L0 0 / 反例四态 / 两层相乘 / 缺波动率抛错）',
            'python d/test_guard.py → exit=2（设计内负控制 BLOCKED）；'
            'NAJIA_TESTSET_ALLOW=1+unlock_id → read 819295 行 exit=0（正控制）',
        ]
if not hit:
    print('未找到目标条目')
    raise SystemExit(1)
iss.append({
    'id': 'R59-TRIM-DEAD-PATH', 'severity': 'minor', 'area': '风控传导 · 结构性事实',
    'claim': 'trim「比例放行」在当前配置下端到端结构不可达：h_strategy×h_regime=1.0 且 '
             't_low=0.26 > λ/N（L3 0.2125），凡准入票 w_target=s0≥0.26 全部顶在单票上限 λ/N，'
             'N 票×λ/N=λ 恰好填满门 → 每档要么全放行到门、要么 room=0 整笔拒，'
             '0<room<w 的部分削减在 run_day 永不触发',
    'criterion': '判据与机械差异演示固化在 scripts/verify_throttle_wiring.py 直调层（已做）；'
                 '若将来 h<λ/N÷t_low 或 t_low 下调，端到端差异重新可达，届时守卫脚本的结构性事实'
                 '陈述会自动翻转。不修产品：数学必然非 bug',
    'status': 'open', 'created_in': 'r59-seg4',
    'evidence': ['verify_throttle_wiring.py 输出：结构性事实 h=1.0 t_low=0.26 vs λ/N=0.2125 → '
                 '部分放行不可达；直调层 ② granted=0.05 kind=trim 证明闸门函数本身支持削减'],
})
json.dump(d, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('issues_59 更新完成，共', len(iss), '条')
