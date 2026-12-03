# 基线与尺子留痕 · 2026-11-26（第 24 轮 · R24-03 / HR-27）

## 这次动了什么

| 项 | 值 |
|---|---|
| 旧基线（`accept/_check_baseline.sha256` 原值，2026-11-17 立） | `db3a92d530feeb6c18d1df2c2f83aa826cfa480181d14e6a11a9ec360cf92856` |
| 改前 `accept/check.py`（本轮开工时的实际文件） | `6c7e3155b3be60ccb4ad9c6f9cb0e9d2ccf99133bec54aef207c7fc8f8ead589` |
| 改后 `accept/check.py`（新基线） | `6e2e70cf8b2036da6455713bdadbe4c514863af51c59e32cdfedf060b5b2724b` |

三个指纹互不相同，说明：

1. **基线一直比尺子旧一个版本**（`db3a92d5` 是 11-20 16:08 那版，报告首段因此常年带
   「检查器完整性告警：本次结果不可采信」）。这是 R24-03 的前半条。
2. **本轮真的改过 `check.py`**（`6c7e3155` → `6e2e70cf`），所以必须有 diff 存档 ——
   这是 R24-03 的后半条（旧实现只改一行数字，等于给任何改动背书而不留痕）。

## 存档内容

- `check_before.py` —— 本轮开工时的完整文件（= `6c7e3155`，同时备份在
  `E:\_NAJIA_ARCHIVE\round24_devB\check.py`）
- `check_before.sha256` / `check_after.sha256` —— 改前 / 改后指纹
- `old_baseline.sha256.txt` —— 被替换下来的旧基线值
- `check.py.diff` —— 改前 → 改后的 unified diff（71 行）

## 本轮 diff 的两处实质改动（都不改任何判定阈值/枚举）

1. **MOD-D6 列名兼容**（R24-12）：原因列认 `suppressed_reason` 或 `reason`；两个都没有
   → 判 FAIL（旧实现把缺列当成「0 发单」判过）。已发单行数改由 `emitted` 列直接计数。
   判定本体抽成 `_judge_orders_df()`，供反向控制组走同一段代码。
2. **局部结果不许覆盖完整验收**（R24-01）：只有跑满 A–F 六组才允许写
   `accept/_last_check.json`；`--modules` 单跑或 `--groups C` 这类局部抽查一律另存
   `_last_check_part_<时间戳>.json`。**不改任何 PASS/FAIL 判据**。

## 为什么这次可以刷新基线（而不是「替没有会签的改动背书」）

T1 的历史记录写过：「更新基线等于替那次没走会签的改动背书，须由主 Agent 或老板定」。
本轮刷新是基于**显式指令**（team-lead 第 24 轮任务单 R24-03：「把
`accept/_check_baseline.sha256` 更新到当前 `accept/check.py` 的真实 sha256；旧指纹与
diff 落盘存档」），并且：

- 旧值、改前值、diff 全部落盘在本目录，任何人可复核「尺子被改过什么」；
- 本轮两处改动都已写进 `result_24b.json` 的 `signoff_requests`，**待审核方追认**；
- 未自批：`signoff` 状态标 `pending`，不是 `approve`。

回滚：`cp accept/_drills/20261126_devB_baseline/old_baseline.sha256.txt accept/_check_baseline.sha256`
（基线回落），`cp accept/_drills/20261126_devB_baseline/check_before.py accept/check.py`（尺子回滚）。
