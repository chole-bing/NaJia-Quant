# W3 框架交接（2026-11-17 · 执行方 → DSH）

> 范围：只写"框架改了什么、为什么、怎么验"，不含任何指标参数、买卖语义、策略结论。
> 策略参数与买卖条件转化按用户指示交给 DSH，本文不做建议。

## 一、一句话结论

框架原来只能过自研的小样本公式，**真实通达信公式一份都进不了库**。本次修掉 4 个缺陷、
补 1 个回退入口、补 1 道独立回归；`_selftest_all` 仍是 **238/238**（未改基线数字），
独立回归 **9/9**。

## 二、改动清单（逐条给理由）

| # | 文件 | 改动 | 为什么必须改 |
|---|---|---|---|
| D1 | `parser/tokenize.py:87` | `Token("OP", ":=" if op == "=" else op, ...)` → `Token("OP", op, ...)` | 旧实现把每个裸等号改写成 `:=`，`cmp_expr` 认不出等值比较，语句提前结束、下一个 `:=` 抛 ParseError。**任何含 `A=B` 的公式都解析失败** |
| D2 | `parser/strip.py` step7 | 新增空右值赋值拦截；`StripResult` 增 `empty_assign_dropped` | step6 抹掉 `STRCAT/CON2STR` 后留下 `X:=`；原正则 `(.+)` 匹配不到，残句进净文本必崩 |
| D3 | `parser/tokenize.py` | `NaN` 词法化为数值常量（原被当变量名） | step4 把 `DRAWNULL` 改成 `NaN`，到词法层却当标识符，`undefined_refs` 把每条带 `DRAWNULL` 的输出报成未定义 |
| D4 | `parser/strip.py` selftest | S3 断言从"字符串里有 NAN"加严为"**能解析且 NaN 非未定义引用**" | 旧断言只查三个字母，正是它让 D1–D3 全数穿过 238 项自检。**只加严，不新增条目，238 不变** |
| F1 | `batch.py` | 新增 `retry` 子命令（第 7 个） | 原实现**没有任何回退入口**：条目进 X1/X2/X9 后想重跑只能手改 `state.json`，等于绕过账本。现命令只退 S0，`history` 记 `retry_reason` + `prev_fail_reason`，原失败原因不抹 |
| F2 | `_e2e_w3.py` | `_clean()` 改为在 `_isolate()` 建的临时根内执行；`run_kh` 的 `LEDGER/LOCK_PATH/RUNS_CSV` 一并重定向 | **原实现直接 `shutil.rmtree` 真实 `work/` `_ledger/` `packages/`**。61 号 §1 规定开工必跑 `_selftest_all`，等于"跑自检 = 清账本"。已实测踩中两次（账本整个消失、`status` 显示条目 0） |
| F3 | `b/_regress_w3.py` | 新增独立回归 9 项（`python -m b._regress_w3`） | 238 是审计方引用的基线数字，不能随便加条目；故用独立文件补覆盖，保持"换执行方都一样" |

## 三、验证方式（可复现）

```
cd "E:\Deepseek Harness Project\纳佳量化工作台\quant"
python -m _selftest_all        # 期望 合计 238/238
python -m b._regress_w3        # 期望 合计 9/9
```

账本不再被自检删除的实证做法：在 `b/_ledger/` 与 `b/work/` 各放一个哨兵文件，跑完
`_selftest_all` 后两个哨兵仍在（已在本次执行中验证）。

回滚：`b/_bak/20261117-1136_frame/` 存了改动前的 `tokenize.py` `strip.py` `funcs.py` `batch.py`。

## 四、当前卡点（需要 DSH 或审计方裁，不是执行方能改）

| # | 卡点 | 现状 |
|---|---|---|
| C1 | `BASE_COLUMNS` 无 `DATE` | KDJ 的 `NEWDT`/`SDAY` 用日历判换日。`run --to S2` 按 59 号 §五 抛退出码 3 停下 RAISE（行为正确）。**能否加 DATE 到基础列，属契约变更** |
| C2 | `CONST` 不在白名单 | 布林 `VLO/VHI`，仅服务画图槽 `DRAWBAND/NOTEXT*`。是"剥掉"还是"扩白名单"，需裁 |
| C3 | `CURRBARSCOUNT` 不在白名单/基础列 | 布林 `BSHOW`，同上 |
| C4 | 真信号被当孤儿删除 | KDJ 的 `BSIG/SSIG` 只出现在 `DRAWTEXT` 里，画图行剥掉后被 step7 判为"从未被引用"。已写入 `dropped_unreferenced`（契约要求可见），但候选表里不会出现它们。**人工闸勾选前必须先看这一栏** |
| C5 | S6 对拍硬依赖 `_ledger/bars.csv` | 61 号 §1 原文说缺它只会让 `triggers_250d` 写 `NA`；实测 `batch.py:686` 是 `RuntimeError` 硬失败。文档与实现不一致，需裁口径 |

## 五、一次性提醒

- `run --to S2` 目前遇首个 `ContractGap` 即整批中止（契约要求停下 RAISE，未改）。所以
  KDJ 卡在 C1 时，排在它后面的布林那份不会被执行。
- 新增的 `retry` 是**第 7 个命令**，超出 61 号 §2 列的六个。属 CLI 表面扩张，
  请审计方签核后再写进契约，否则下一个执行方会按六命令的文档找不到它。
