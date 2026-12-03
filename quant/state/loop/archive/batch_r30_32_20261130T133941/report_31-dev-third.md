# 第 31 轮 · 第三段（round31c）开发日报

时间：2026-11-29 21:46–21:56。范围：只执行 `ruling_31.json` 中 `executed=false` 的 4 条 L2，均 `choose=B`；`R30-05`/`R31-01` 旧裁定未碰。证据：`evidence_31.json#E10–E13`；回写：`result_31.json` closed 4 条、`ruling_31.json` executed=true。

---

## R31-08/B — 复盘页假数先挡住（closed）

**改什么**：`ui/api/live_adapters.py::_accounting_warning` 只读汇总 `e.db`：
`trades(account='sim', side='buy')` 累计买入 404362.2 元，`e.config.INIT_CAPITAL` = 100000，
`overdrawn=true`。`ui/presenter.py::present_e_report` 透传 `metrics_usable=false`；
`ui/static/pages/review.html::renderSummary` 渲染红字横幅 + 收益率/胜率/盈亏比/回撤置灰并标「不可用」。

```
cmd: cd quant && PYTHONIOENCODING=utf-8 PYTHONUTF8=1 .venv/Scripts/python.exe -c "from ui.api.live_adapters import adapt_e_report;from ui.presenter import present_e_report;raw=adapt_e_report();d=present_e_report(raw,{});aw=d['accounting_warning'];print('AW_PRESENT','accounting_warning' in raw);print('AW',{k:aw.get(k) for k in ('cum_buy','capital','cum_buy_disp','capital_disp','overdrawn')});print('METRICS_USABLE',{k:v['metrics_usable'] for k,v in d['summary'].items()})"
out: AW_PRESENT True
     AW {'cum_buy': 404362.2, 'capital': 100000.0, 'cum_buy_disp': '404,362.20', 'capital_disp': '100,000.00', 'overdrawn': True}
     METRICS_USABLE {'sim': False, 'live': False}
html: grep -c 'accounting_warning|不可用|color:#b3261e' review.html → 7
```

**控制组**：改前 `curl /api/e/report` 的 data keys 无 `accounting_warning`，HTML 全文 0 命中，假数照常显示；改后 `overdrawn=True` 且 7 处红字/置灰代码。账本 `(count,sum)` 改前改后都是 `(218, 506347.9)`，未写库。**约束**：不改账本历史 —— 满足。

---

## R27-01/B — 0 包事实变 FAIL + 按钮前置拒绝（closed）

**改什么**：`accept/check.py::chk_B` 的 B1/B4/B5 在「0 个 official 包」分支由 `rec(WARN)` 改 `fail(FAIL)`；
`ui/api/jobs.py::build_argv` 的 `b/package` 分支无包时抛 `ActionError(NO_PKG, http=409)`，不再起作业等 exit_code=3；
`ui/static/pages/convert.html` 出包卡常驻红字「当前 0 个包可升级（b/packages 不存在）」。

```
cmd: cd quant && .venv/Scripts/python.exe accept/check.py --all --modules 2>&1 | grep -E 'B1|B4|B5' | head -3
out: FAIL | B1 | FAIL：0 个 official 包（b/c 包 12 个，rank 全为 draft）→ 升级路径不存在；run 级替代证据（不抵充正式包）：…
     FAIL | B4 | FAIL：B 模块无任何包（b/packages 不存在）→ Q9 一致率记录无从核对，当前 0 个包可升级…
     FAIL | B5 | FAIL：仅 0/12 个包 Q11 可自证（0 个 official 包）；未达标（缺 sha_a/sha_b 或 C6 未过）：…

cmd: .venv/Scripts/python.exe -c "from ui.api import jobs;ctx=jobs._context('b/package',{},{});jobs.build_argv('b/package',ctx)"
out: ACTION NO_PKG HTTP 409
     MSG 当前 0 个包可升级：b/packages 不存在或无 package.json；升级链路（方案 A）待 R31-05 证据链出来后另排一轮
html: grep -c 'b-pkg-gate|当前 0 个包可升级' convert.html → 2
```

**控制组**：改前同样命令输出 `WARN | B1`、`WARN | B4`、`WARN | B5`（不计硬失败，整轮照样绿）；
`build_argv('b/package')` 返回 `scripts/b_upgrade.py` argv（起作业到 exit_code=3 才暴露无包）。
改后三条全 FAIL + 409 当场拒绝，不落 job、不起作业 —— 证明判定真会变红。
**会签**：改判定分支属 §3.1 变严会签类，`ruling choose=B` 即授权；未改阈值、未删断言。**约束**：不许静默当通过 —— 满足。

---

## R31-02/B — 钱相关参数 locked 只读（closed）

**改什么**：`ui/api/config_bridge.py` 新增 `MONEY_LOCKED_KEYS`（14 项：本金/现金预算/总仓位/行业仓位/TopN/手数/最小发单/佣金/滑点/最低佣金），
在两处 group 构造中强制 `tier="locked"`、`editable=false`；
`ui/static/pages/params.html` 新增 `isMoneyLocked`，在 rowHtml/refreshRow/setValue/pointerdown/click/enterEdit/range 六处拦截编辑；
`ui/api/param_api.py::post_apply` 对钱相关 `ui_key`/路径整批拒写。

```
cmd: .venv/Scripts/python.exe -c "import sys,collections;sys.path.insert(0,'ui');from ui.api import config_bridge as cb;r=cb.adapt_d_config();flat=[p for g in r['groups'] for p in g['params']];print('TIERS',collections.Counter(p.get('tier') for p in flat));print('FIXED_STILL',sum(1 for p in flat if p.get('tier')=='fixed'))"
out: TIERS Counter({'suggest': 41, 'fixed': 15, 'locked': 14})
     MONEY_LOCKED [14 项全部 ('…','locked',False)]
     FIXED_STILL 15

cmd: .venv/Scripts/python.exe -c "import sys;sys.path.insert(0,'ui');from ui.api import param_api as pa;r=pa.post_apply({},{'dry_run':True,'changes':[{'ui_key':'chain__total_asset','value':200000,'reason':'test'}]});print('MONEY_BLOCK',r.get('ok'),r.get('error_code'))"
out: MONEY_BLOCK False PRECHECK_FAILED R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签
     NORMAL True 预演完成，未落盘（普通参数未误伤）
```

**控制组**：改前实测 `TIERS Counter({'suggest': 49,'fixed': 21})`、`locked=0`，
`chain__total_asset` / `cost__COMMISSION_RATE` / `cost__SLIPPAGE_TICKS` 均为 `suggest` 可改；
`params.html` 无 `isMoneyLocked` 守卫。改后 14 项 `locked` 且 `editable=false`，前端六处拦截 + 后端 PRECHECK_FAILED。
**不解锁承诺**：`fixed` 21→15 只因其中 6 项钱相关升级为 locked（更严）；其余 15 项仍 fixed，无一项变成 suggest/free/editable=true。
**约束**：锁定项只读展示、前端不可改；不许解锁已锁项 —— 满足。

---

## R31-05/B — b/runs 证据链缺口清单（closed）

**改什么**：新增只读脚本 `scripts/b_runs_evidence_gap.py`，产出 `reports/b_runs_evidence_gap.md`（52 行）。
逐 RUN、逐包（12 行表格）、逐字段列缺口；不跑新 trial、不动 G4 阈值、未创建 `b/runs`（建链路属方案 A）。

```
cmd: cd quant && PYTHONIOENCODING=utf-8 PYTHONUTF8=1 .venv/Scripts/python.exe scripts/b_runs_evidence_gap.py
out: WROTE reports\b_runs_evidence_gap.md  lines=52
     PKG 12 MISSING_Q11_PAIR 12
报告要点：
     b/runs/ 存在？否 —— MISSING：连一条可引用的 run 证据目录都没有
     RUN-001 有 gate_report/breakdown/rounds；RUN-002/003/G8PROBE/R10G8 三项全缺
     12 包中 official 0 个；sha_a 12/12 缺、sha_b 12/12 缺、rank=official 12/12 缺、run_id 12/12 缺、kh_run_id 9/12 缺
     trials 共 106 条（裁定文写 98 条，如实标注口径差）；p_value/t_stat/n_effective/effect_size 均 MISSING，run_id 有
```

**控制组**：改前 `ls b/runs` → `No such file or directory`，无任何缺口文件，只有「样本不足」的说法；
改后有 52 行清单，`grep -c 'sha_a|缺哪些字段'` = 13，字段/包/run 三级全覆盖。
**诚实标注**：实测 106 条与裁定文 98 条不一致，清单写明口径差不强行对齐。**约束**：不许只写「样本不足」 —— 满足。

---

## 回归 / 纪律自检

- `py_compile` 7 文件全 PASS；`node --check` params.html JS OK；B1/B4/B5 由 WARN 变 FAIL 是裁定要求的预期变化。
- 未碰 `_AGENT-LOOP/`、`accept/_loop_gate.py`、automation、券商接口与金额类参数真源。
- 备份 `quant/_bak/r31c/*.r31c.bak` 9 份；临时脚本只在 `E:\_NAJIA_TMP`；时间戳取真实系统时间，无未来时间戳。
- 4 条证据改完后逐条立即追加（E10→E11→E12→E13），非最后补写。

## 我替你做的决定（主 Agent 裁定，非我自选）

| 条目 | ruling choose | 本段执行 |
|---|---|---|
| R31-08 | B（先挡假数字） | 红字 + 置灰，不动账本 |
| R27-01 | B（0 包变 FAIL + 前置拒绝） | B1/B4/B5 FAIL + 409 |
| R31-02 | B（先锁住） | 14 项 locked，无解锁 |
| R31-05 | B（先出证据链） | 三级缺口清单，不跑新 trial |

A 方案（分账 / 建包链路 / 补出处 / 加样本）按裁定留待下一轮，本段未做。
