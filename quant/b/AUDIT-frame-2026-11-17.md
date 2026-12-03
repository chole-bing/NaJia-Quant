# W3 框架审计（2026-11-17 · 执行方自审，非第三方审计）

> 只审框架代码本身。两份通达信公式仅作输入样本，不含任何策略语义判断。
> 结论分级：**A = 会让产物说谎**（最危险，看产物看不出来）；**B = 会让整批静默失败**；**C = 与契约/铁律不符**。
> 本文只列问题与证据，未改任何代码。修不修、按什么口径修，由 DSH / 审计方定。

## 修复状态（2026-11-17 更新）

| 编号 | 状态 | 落点 |
|---|---|---|
| A1 人工闸可伪造 | ✅ 已修 | 新增一次性 GATE TOKEN（`_issue_gate/_verify_gate/_burn_gate`）；明文只在 `run --to S2` 终端输出出现一次、不落盘；`apply-map` 无口令即退出码 3；token/候选集合指纹/时效三重校验；`signal_map.confirmation` 写可核对证据 |
| A2 decision 被覆盖 | ✅ 已修 | `build_awaiting_map` 先从旧表捞回非空 decision，再重写 |
| A3 n_trials 恒 1 | ✅ 已修 | 由 `run --n-trials` 传入；包内新增 `n_trials_source` 标注来源 |
| B1 无逐项异常隔离 | ✅ 已修 | `cmd_run_s3_s7` 逐项 try/except；ContractGap 仍透传整批停下，其余异常落 X3 并继续 |
| B2 对拍窗口不同源 | ✅ 已修 | 回测区间默认跟随 `bars.csv`；`_do_compare` 增加"窗口必须相交"断言 + 重叠不足 20% 告警 |
| B3 退出码 2 被借用 | ✅ 已修 | `EXIT_ENV = EXIT_FAIL`，不再占用契约的"参数错"档 |
| C1 全站 CRLF | ✅ 已修 | 22 处 `write_text` 全部加 `newline="\n"`；CSV 写入统一 `lineterminator="\n"`。实测产物 CRLF=0 |
| C2 `kind` 死分支 | ⏸ 未修 | 属契约与实现的矛盾，需 DSH 裁：删除契约字段，或让 state 候选真的进表 |
| C3 锁双重释放 | ✅ 已修 | 去掉 `except` 分支里的 release，只留 `finally` |
| C4 标的区间写死 | ✅ 已修 | `run --stock/--start/--end` 外置；默认值不变 |

验证：`_selftest_all` 全绿（W3 小计 161/161，端到端由 22 增至 27 项）；独立回归 `b._regress_w3` 11/11。
注：总自检条数会随 W4（`c/`）被并行修改而变动，W3 小计是稳定口径。

**A1 的诚实边界**：同机同权限下，执行方若主动去读终端输出再冒用口令，框架拦不住。
本修复把"顺手默认填表"抬成"必须显式拿口令 + 全链留痕"，不构成密码学防伪造；
真正的第二方证明需要外部信任根。

## A 级：产物会说谎

### A1｜人工闸的证据可以被执行方自己造（**最高危**）

- `batch.py:511-515`：`decided_by` / `confirmed_by` 硬编码字符串 `"user"`，`confirmed_at` 取 `_now()`。
- `check_pkg.py:136-158` C4 的判据只有两条：`confirmed_by` 非空、`confirmed_at` 晚于 `generated_at`。
- 组合起来：**任何执行方只要往 `decision` 列填值再跑 `apply-map`，产出的包就带一份"合法"的人工勾选证据。**
  61 号 §3 把这条列为硬红线（"你替用户勾了……从产物上完全看不出来"），
  铁律 2 也给 `review_status` 设了自签禁令，但 `signal_map` 这条同源红线在框架层**没有任何防线**。
- 现有自检 K4/K5 只测"缺 confirmed_by"和"时间早于候选生成"，测不出伪造。

### A2｜人工填了一半会被程序静默清零

- `batch.py:435` `build_awaiting_map()` 用 `open("w")` 整表重写，`decision` 列硬写 `""`（第 431 行）。
- 调用点：`main()` 里每次 `run --to S2` 成功后**无条件**重调（`batch.py:1009`），哪怕本次一条新条目都没有。
- 后果：用户填到第 8 行，中途跑一次 `run --to S2` 看状态 → 前面 7 行全没了，**无任何提示、无备份**。
  和之前 `_e2e_w3` 的 rmtree 属同一类：框架自己吃掉人工输入。

### A3｜`n_trials` 恒定 1，包会低报试验次数

- `batch.py:826` `"n_trials": 1` 为字面量，无入参、无来源。
- 同一公式改参数重跑十次，出的每个包都声称"只试过 1 次"。DSR 类判据直接吃这个数。

## B 级：整批静默失败

### B1｜没有逐项异常隔离，一个未知异常吃掉整批

- `cmd_run_s3_s7` 的 for 循环体内**没有总兜底**（`batch.py:545-658`）。只有 `emit_kh.CodegenError`、`RK.KhError`、`RK.KhLocked` 被捕获。
- `main()` 只 `except ContractGap`（`batch.py:1019`），其余异常直接冒泡成 traceback。
- 后果：第 3 个条目抛 `KeyError`/`OSError`/`json.JSONDecodeError` → 进程带栈退出，第 4–N 个永远不处理，
  第 3 个停在半态（S4 产物已写、state 未推进），且没有任何"我死在哪"的账本记录。
  产线不是单脚本，这一条会让无人值守彻底失效。

### B2｜对拍两侧的日历不同源（e2e 结构上测不出来）

- 原公式侧：`_load_bars()` 取 `_ledger/bars.csv` 的 **tail(250)**（`batch.py:373`）。
- 策略侧：kh 回测区间写死 `20200101–20241231`（`batch.py:571`），`trades.csv` 的日期落在 5 年里。
- `batch.py:710` 用 `d in buy_days for d in dates` 对齐 —— dates 只有 250 天。
  **只要 kh 的成交日不在这 250 天内，`strat_buy` 全 False → recall=0 → 直接 FAIL**，而失败原因会显示成"策略漏信号"，指向完全错误的方向。
- 为什么一直没暴露：`_e2e_w3.py:175` 的假 kh 用**同一份 `dates`** 写 trades，两边天生对齐。
  测试用自己的数据构造方式把这个接缝补平了，等于没测。

### B3｜退出码 2 的语义被占用

- 契约（61 号 §2）：`2 = 参数错`。
- 代码：`EXIT_OK, EXIT_FAIL, EXIT_ENV, EXIT_CONTRACT = 0, 1, 2, 3`（`batch.py:71`），
  而 kh 锁被占时 `worst = max(worst, EXIT_ENV)`（`batch.py:583`）→ **返回 2**。
- 自动化按契约分流会把"锁被占"读成"参数错"，进而去改参数或重试。契约里没有"环境不可用"这一档，代码自己借了个号。

## C 级：与契约/铁律不符

### C1｜全站 CRLF，违反铁律 5

实测（本机当前产物）：

```
work\<id>\01_strip.json   CRLF=337  LF-only=0
work\<id>\state.json      CRLF=10   LF-only=0
_ledger\INBOX.csv         CRLF=3    LF-only=0
```

- `Path.write_text()` 默认 `newline=None`，Windows 下把 `\n` 翻成 `\r\n`。
- 受影响写盘点：`state.json`、`01_strip.json/.md`、`02_candidates.json`、`03_signal_map.json`、
  `04_config.kh`、`05_*`、`06_*`、`07_package.json`、`package.json`、`06_diff_report.md`。
  只有 `04_strategy.py` 用了 `newline="\n"`（`batch.py:565`）——**恰好是最该管的那个管了，其余全漏**。
- 讽刺的是 W4 面板专门有一组自检叫"CRLF 静默改写导致跨平台 sha 不一致"（14/14 通过），
  W3 自己在全站踩同一个坑。

### C2｜`kind` 契约值形同虚设，`state` 分支是死代码

- 契约（59 号 §六）：`kind` 只能是 `bool` / `state`。
- `batch.py:430` 硬写 `"kind": "bool"` —— 因为 `bool_candidates` 只产出布尔量，`state` 永远不可能出现。
- 于是 `batch.py:481` 那条"全部候选都是 state → X2"的判断永不成立，是死分支。
  真正"只有状态量"的指标在 `run_to_s2` 就已经 X2 掉了，走不到人工闸。
- 结论：契约字段 `kind` 目前没有任何信息量。

### C3｜kh 锁双重释放

- `batch.py:587-599`：`except RK.KhError` 分支里 `RK.release_lock()`，同一段又带 `finally: RK.release_lock()`。
- 目前无害（第二次 release 见锁不在会返回 False），但"释放两次"的写法在锁这种资源上不该留。

### C4｜回测标的与区间写死，产线缺参数入口

- `batch.py:570-571`：`stock_list=["510300.SH"]`、`start="20200101"`、`end="20241231"` 全是字面量，无 CLI、无 config。
- 这是**框架缺口**（不是参数取值问题）：任何指标都只能对 510300.SH 的 2020–2024 做对拍，
  想做第二个标的/第二段区间必须改代码，改代码就要重跑基线。

## 没验证的部分（诚实披露）

- 真 kh 调用（参数拼装、结果目录发现、trades 列名）仍未对拍，端到端用的是合成目录。
- `check_pkg` 的 11 项我没有逐项审实现，只读了 C4。C1–C11 的口径符合性需要审查方另外过。
- `emit_kh.py`（666 行）与 `funcs.py` 的数值实现只做了白名单与候选抽取层面的验证，未逐函数对拍。
