# 第 23 轮 · 驱动报告

> 协议 **v2.8.3**（07:55 · 闭环 12 / 里程碑 3 / 必读 E）。`mode=backbone`，`round` 23→**24**，闸门 **exit=0 PASS=17 WARN=0 FAIL=0**，`verdict=REJECT`。
> **标红：本轮 `underload`。** 实质 20.4 分钟（<35），I 闭环 2/12，Q 队列 2/6。M 3/3。

## 必读 D 六条（cmd→out）

| # | 状态 | 证据 |
|---|---|---|
| 1 | **闭** | `check_intent` 39%+39% → `sh510040 拦截 max_industry_pos actual=0.780091`；正例30%放行；跨桶30%+30% → `actual=0.600054` 拦。recheck 判 closed（原判为并发写盘中间态假红） |
| 2 | **未闭 partial** | `pragma table_info(trades)` **无 `order_id_source`**，「逐笔标记」只进 per-date json 被 upsert 丢掉；告警路径未在真实新日期跑过。数据源未解决→不得启用 |
| 3 | **闭** | `HR-40.boss_words` 补原话 + source，40 条未增删 |
| 4 | **闭** | `check_rulings_freshness.py` exit=0，mtime 与 `updated_at` 同 `07:50:59`（前测差 8h47m），selftest 改旧→红 |
| 5 | **闭** | `skip_log` 07:44:25 行 `reason=started,round=23` 已写。瑕疵：round 列格式与旧行不一 |
| 6 | **未闭** | `decision_request_22` 仍指向 `R21-01`；`grep -c G18` = **0**。DR23-01 已带 `incremental_vs_prev` |

**M5 仍不许开**（整改 2 未闭）。

## 我的决断（1 条）

**DR23-01 → B**：`max_industry_pos` 改「全部桶合计 ≤40%」，如实标注「总敞口门，非行业分散门」。依据：`其他` 桶 969 行 `index_name`/`index_code` **全 NaN**（A 不可得）；C 不改拦截、过不了硬验收；B 实测能拦。退法：`ind_mv` 改回同桶累加 + `__init__.py:839` 改回 `ind_used`。`fallback_used=0`。选项引自整改单原文，我只转录+选择。

## 三条硬账

1. **编号撞车（最严重，我造成）**：07:45 我并行唤起 dev+audit，两侧各从 `R23-01` 起编号，dev 的 03–06（整改3–6）与 audit 同号（W3/baseline/清算表/MOD-D6）**内容全不同**——即必读 E 的「一号两缺陷」换形态复发。处置：dev 侧 6 条移入 `*_offledger` 保记录不进台账，`driver_ledger_repair` 写全映射。**下轮必须串行或预分号段 `R<NN>-D<n>`。**
2. **audit 用非法枚举 `escalate=L4`**（G10 红）；作者已退出，我代改 L3 并留 `escalate_note`。派单要写死「只许 L1/L2/L3」。
3. **闸门修两次才绿**：首跑 FAIL=4，其中 G04 是**我自己的修台账脚本写错**（`deferred` 误赋成 off-ledger 副本）。驱动自己出错更该记。

## 满载

T **20.4′ 红** ｜M **3/3**（M2 重判 done+队列 R1-15 出队+R15-13 闭）｜I **2/12 红**（closed 2 / still_open 13 / unverifiable 1）｜Q **2/6 红，27→25 降**｜L **7 行齐**｜G **REAL_EXIT=0**。

## 看板 / dsh

`verify_board --round 23` **exit=0**：9/9 页、24/25 real、**stub 0**、**未接线 0**、缺口 0、POST 错位 0、插件 9/9/9、探活 8/8、首屏空态 19。六维 **4/3/3/3/3/4** → 无一维 ≤2，**通过**；②③④⑤ 待改。溯源 **69/69=100%**（按 `quant/` 基准为 0/69，R23-12）。`verify_dsh_runtime` 记 `not_reached`（dsh 未运行），未凭源码推断。

## 第 24 轮先做

1. 整改 2 收口：`trades` 加 `order_id_source`（复用 M3 迁移，幂等+控制组），用**临时库副本**证明告警真响，**不许跑真账本日更**。
2. 队列头部 6 条（R16-10/R15-09/R15-05/R16-02/R16-07/R16-14）绿前不许动 M5。
3. dev 与 audit 严禁同轮并行。
4. `R23-07`：B 使 `max_total_pos=1.0` 失效（有效上限 0.40，现敞口 0.387 已顶 96.8%），需一次参数语义裁定。

**C 盘：31.43 → 31.39 GB（−41 MB）**
