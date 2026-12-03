# 第 2 轮 · 快轮：上一次复核说「修好了」的那条仍然好，其余 17 条一个都没动，且基线自己算不平

本轮为**快轮**（时间盒 24 分钟，白名单 5 项）。自检三字段**不是本轮实测**：`total=356 / pass=356 / failed=[]` 来自**第 1 轮**（`recheck_1.json`，2026-11-24 16:39）。本轮只比对了 `checklist_hash` 与分母指纹，没有重跑 `_selftest_all`（白名单第 4 项的口径：每 3 轮跑一次全量）。

`frozen.json` **不存在**——第 1 轮没有任何 issue 达到冻结阈值，这是事实，不是缺件。因此本轮「未闭环项」= `carryover` 的 17 条（R1-02 ~ R1-18）。

新基线 `state/loop/baseline.json` 已重写：`356 + 0 == 356`，算式自洽；旧基线（`330 / 329 / 2 组`，其中 `329+2=331≠330`）已原样归档到 `archive/baseline_20261124T173555.json`。**旧基线的自算错误见 R2-01**，不是本轮新基线的问题。

---

## 我这轮查了什么（覆盖矩阵摘要）

覆盖矩阵 **28 项**：`pass 11 / fail 17 / blocked 0 / skip 0`。逐项明细见 `issues_2.json` 的 `coverage` 字段。

白名单 5 项的执行情况：

| 白名单 | 做法 | 结果 |
|---|---|---|
| ① 上一轮 closed 条目（仅 R1-01）逐条重跑 | 原 4 条判据全跑：单一来源、在用代码旧根命中数、合法标的出包、非法标的负例 | 4 项全过，R1-01 维持 closed |
| ② carryover 未闭环项（17 条） | 逐条：相关文件 mtime 全部早于第 1 轮复核完成时刻（16:40:25）+ 重读决定性判据行 + 能跑的复跑 | 17 条全部仍在，无一条被顺手修掉 |
| ③ 本轮新发现主缺陷（1 条） | R2-01：基线三字段算不平 + 分母脱节，带完整证据 | 已展开，见下 |
| ④ 分母与 checklist_hash | 只比指纹：`check.py=db3a92d530fe`、`_selftest_all=aa0ec335620c`，与基线记录逐字一致 | 指纹未漂移；分母与基线不一致（330 vs 356） |
| ⑤ 主流程日志有无 `data\_test` | grep 全部 `logs/*` | 0 处命中 |

白名单外的检查项一律 `deferred`，本轮未抽样：L1 统计正确性重算、L2 门的负例探针（除 R1-02）、L4 表头与产物、L5 日更自动跑通、L6 契约快照与原件逐条比对、L7 看板参数血缘。

---

## 修好/发现的问题（按离钱远近排序）

**没有「修好了」的条目**——第 1 轮判 closed 的 R1-01，本轮四条判据重跑仍然成立（`True True`；在用 py 旧根 0 命中；510300.SH 放行且 `c.build --selftest` 26/26 含 B5 出包成功；999999.SH 被拒并给出原因）。

1. **R1-04（blocker，T2）**：在线跑批仍不把候选夏普数组传给 G5，`var_sr` 恒为 0。全仓 `trial_sharpes` 只在 `pa4_regrade.py` 传，`engine/runner.py` 零命中。→ 试验次数对显著性结论**毫无影响**，这是「多试几次总能撞出好因子」失控的根子。
2. **R1-05（blocker，T2）**：PBO 块内统计量仍是块内平均收益（`gates.py:156` `np.nanmean`，167-168 再取均值），不是夏普。→ 排名可以整体反过来。
3. **R1-06（blocker，T2）**：三个 C 包 kh 窗口全是 `20200101→20241231`，切分点 2023-12-29 之后的数据全被吃进回测。
4. **R1-03（blocker，T2）**：draft→official 仍然零校验（函数体只有三个 raise 加写字段），且 B 写 `package_rank`、C 读 `rank`，升级后 C 侧仍当 draft。
5. **R1-07（blocker，T3）**：`bars.csv` 1226 行覆盖到 2026-11-13；`_LOCK.json` 只有四个键，连目录清单都没有 → 隔离无从谈起。
6. **R1-02（blocker，T1）**：C 渲染器自检成功路径 26/26，但出包失败时仍 `KeyError('package_dir')`，一条结果都不打印（自检缩表）。
7. **R2-01（blocker，T1，本轮新发现）**：旧 `baseline.json` 三个字段自相矛盾（`pass 329 + 2 组失败 ≠ total 330`），且分母 330 比第 1 轮实测 356 少 26；两个脚本哈希与 env 指纹都没变，差额来自 W4 两组自 `0/0` 变成 `26/26`。→ 标尺自己不准，后面所有「通过率」都不可比。详见下方「我替你做的决定」。
8. **R2-02（major，T3，本轮新登记）**：khQuant 自身复权与成交对不对，项目内无法自证；第 1 轮的问题单里没有这一条（grep 0 命中），按 01 §12 强制补登，`escalate=L3`，七项说明写在 `ask` 里。
9. 其余：R1-09/R1-10（空仓日剔除+硬编码 252、Jaccard 换手高估）、R1-11~R1-14（报告停在 11-17；文档 8 处 238 / 4 处 36 / 1 处九份；验收抓不出上面三条）、R1-15（九字段仍桩，13 个动作未接线）、R1-16（日更停 6 个交易日）、R1-17（配置读坏静默回落）、R1-18（C-0003 存本机绝对路径）、R1-08（池内 2 只 QDII）。

---

## 我替你做的决定（L2 级，你随时可以推翻）

- **R2-01 按「检查集合合法增长」处理，只重定版不追责**：`pass` 没有下降（356/356），差额 26 全部来自 W4 两组由 `0/0` 变成 `26/26`，不是删断言。所以本轮把基线重写成 356/356/[]，并在文件里标注「数值来自第 1 轮，非本轮实测」。**但定版权仍欠一次干净环境的全量实跑**，这条留在 T1 未闭环。
- **R1-03 键名**：建议 B 侧双写 `rank` 与 `package_rank`、C 侧兼容读取，避免迁移历史包。
- **R1-09/R1-10/R1-05 口径**：均按「向保守方向靠」处理（空仓补 0 收益、单边换手、块内夏普）；若开发方选另一支，须在 `decision` 里写明并同步改下游判据。
- 其余 L2 条目（R1-04 夏普来源、R1-06 重出范围、R1-11 报告自动重写、R1-12/R1-13 数字维护方式、R1-14 补哪几条断言、R1-15 先后顺序、R1-16 调度方式、R1-17 失败策略、R1-18 路径存储、R1-08 过滤口径）已在 `issues_2.json` 的 `ask` 里列成二选一，由开发方用 `decision` 回答。

---

## 现在的真实状态

- 环境：C 盘 24.01 GB（全速档）；kh 数据根与 `kh.exe` 均在位；SH 3280 / SZ 3686 / BJ 0；`KH_DATA_ROOT` 三级全空。
- **临时目录落在 C 盘**（`C:\Users\14997\...\client-tmp`），因余量充足未成阻塞，但跑批时仍应按 T0-② 内联把 `TEMP/TMP` 指到 `E:\_NAJIA_TMP`。
- 验收体系：指纹一个月没动（`db3a92d530fe` / `aa0ec335620c`），报告与结果文件仍差 3 天。
- 代码：**自第 1 轮复核完成以来，所有与这些 issue 相关的文件 mtime 都没有更新**（`b/batch.py` 11-20 16:47 为最新，也早于 11-24 16:40）。也就是说，第 1 轮的问题单「提出了」，但「没开工」。
- 结论：`verdict = REJECT`。19 条 issue（17 条 carryover + 2 条本轮新增），其中 blocker 7 条、major 12 条。

---

## 需要你拍板的事

1. **R2-02（L3）**：kh 的成交明细要不要人眼核一次？这是「一致率」这个数字能不能用的前提。不核 = 所有下游结论都建立在一个未验证的外部计算上。建议抽 1 只票 1 个季度比对，半小时。
2. **R1-07（L3）**：测试集怎么收口——把 `bars.csv` 裁到切分点（不可逆，要先备份），还是保留全量但把测试段纳入 kh 链 deny。两条都要人在场。

---

## 技术明细（可折叠）

**本轮命令与关键输出（全部在本机实跑）**

- `.venv\Scripts\python.exe -c "from d.kh_paths import KH_DATA_ROOT,KH_EXE;print(KH_DATA_ROOT,KH_EXE,KH_DATA_ROOT.exists(),KH_EXE.exists())"` → `E:\Quant\khQuant\data` / `E:\Quant\khQuant\kh.exe` / `True True`，exit=0
- 在用 py grep `E:\\量化` → 0 命中；`KH_*` 赋值 6 行，除 `d/kh_paths.py:33/35/37` 外只有 `b/verify/run_kh.py:182`、`c/verify/run_kh.py:44/143` 的 `KH_EXE = CORE.KH_EXE` 别名
- `-m c.build --selftest` → 26/26，含 `B5 出包成功`、`B6b 落盘字节 sha256 = 渲染器 sha256`，exit=0
- `check_universe_available('510300.SH')` → `[]`；`('999999.SH')` → `['universe=999999.SH 在行情库里没有数据（找不到 E:\\Quant\\khQuant\\data\\SH\\999999.db）…']`
- `grep trial_sharpes` → `gates.py:102/230/231`、`scripts/pa4_regrade.py:106`；`runner.py` 无
- `gates.py:156` → `block_ret = np.array([np.nanmean(m[b], axis=0) for b in blocks])`；`167-168` → `tr_mean/te_mean = block_ret[...].mean(axis=0)`
- `backtest.py:77` `if len(row) < min_n:` / `:87` `u = 1.0 - len(prev & cur) / max(len(prev | cur), 1)` / `:101` `np.sqrt(252)`
- 三包 `kh_plan.json` backtest → 全部 `20200101 / 20241231`
- `bars.csv` → 1226 行，`2021-10-27` ~ `2026-11-13`；`_LOCK.json` 255 字节，四键
- 池复算（pandas 直读，未 import `engine.pool`）→ `pool_uniq=143`，`qdii_in_pool=['sh513050','sz159747']`
- `package.json` 键集 → `{'rank': False, 'package_rank': True}`；`kh_result_dir`：C-0001/C-0002=`None`，C-0003=`C:\Users\14997\AppData\Local\khQuant\backtest_results\strategy_c0089e65_20200101_20241231_20261117_120338`
- `_last_check.json` → `2026-11-20T16:16:31` / `db3a92d530feeb6c`；`last_report.md` 首行 `2026-11-17 15:06`、绑定 `e2d02bf1`
- 文档 grep → `36 条` 4 处、`九份` 1 处、`238` 8 处；目录 11 个 `.md`
- `_not_wired` → 15 行（13 个端点 + 定义 + 键名）；`score.py:36-37` `except Exception: return T_LOW, MAX_SYMBOL_POS`
- `state/pipeline` → 仅 `2026-11-18.json`、`2026-11-18.acceptD.json`；最新 `pipeline_20261118.log` 写于 2026-11-19 14:54
- `logs/*` grep `data[\\/]_test` → 0 命中

**诚实边界（01 §12）**：我无法独立验证 khQuant 本身算得对不对。我能验的只是「策略信号 vs 公式信号」是否一致，而两边都是本项目的代码；若 kh 的复权与本地 bars 不同源，两边的「一致」可能建立在同一个错误上。已登记为 R2-02（`escalate=L3`）。

**本轮口径声明**：白名单外全部 `deferred`，未抽样白名单内任何一项；未读 `result_1.json`、未读 `evidence_1.json`、未读 `00` 协议三节之外的章节、未改 `quant/` 下任何业务文件（唯一写入为 `state/loop/` 下四个产物与 `archive/` 一份基线副本）。
