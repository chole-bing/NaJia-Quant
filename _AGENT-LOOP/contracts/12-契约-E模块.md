# 契约 · E 模块（绩效复盘与自动干预）v1

> 版本：v1（2026-11-15）
> 效力：E 模块实现以此为准

---

## 1. 定位与边界

| 项 | 规定 |
|---|---|
| 定位 | 读交割单 → 算绩效 → 出告警 → **生成可执行的干预指令** |
| 输入 | 交割单（双通道）、持仓、账户信息 |
| 输出 | 复盘报告、告警、干预指令队列 |
| 不做 | **不改策略买卖逻辑**（红线）、不直接下单、不猜缺失数据 |

---

## 2. 双通道（`source_channel` 是硬字段）

| 通道 | 值 | 可信度 | 能否触发干预 |
|---|---|---|---|
| CSV 导出 | `csv_export` | 高 | **可以** |
| 截图 OCR | `ocr_screenshot` | 低 | **禁止，代码级拦截** |

### 2.1 OCR 拦截实现（不是靠提示词）

```
if source_channel == "ocr_screenshot":
    该批次记录一律写 status = pending_manual
    该记录不可进入 cooling / validated / executing 任一状态
    干预生成函数直接 return None
```

**`pending_manual` 是终态**：只能人工看完手动处理，系统永不自动推进。

`RAISE-01`：PTrade 能否导出 CSV **尚未核实**。在核实前，E 只能跑 OCR 通道 → 等于**只有看板、没有自动干预**。这是当前最大的功能缺口。

---

## 3. 账户隔离

| 项 | 规定 |
|---|---|
| 账户类型 | `sim`（模拟）/ `live`（实盘），**两套完全隔离** |
| 表 | 各自独立的 `positions` / `performance` / `alerts` / `interventions` |
| 页面 | 顶部必须有账户切换器，默认显示 `sim` |
| 混用 | 代码级禁止：任何统计函数必须带 `account_type` 参数，缺省即报错 |

---

## 4. 绩效指标

| 类别 | 指标 |
|---|---|
| 收益 | 累计收益率、年化、当日盈亏 |
| 风险 | 最大回撤、回撤持续天数、波动率 |
| 交易 | 胜率、盈亏比、平均持仓天数、换手 |
| 归因 | 按策略（`package_id`）、按标的、按 `source_channel` |
| 异常 | 连续亏损次数、单日最大亏损 |

**归因必须区分**：
- 来自 A/B/C 正式包的信号 → 按 `package_id` 归因
- 来自 free-draft 的人工外部策略 → 标 `manual_external`，**单列一行，不混入策略排名**

---

## 5. 告警

| 告警 | 默认阈值 | 可配 |
|---|---|---|
| 连续亏损 | 5 次 | ✅ |
| 回撤突破 | 15% | ✅ |
| 策略 IR 下滑 | 滚动 20 日 IR < 0 | ✅ |
| 换手异常 | 日换手 > 3 倍均值 | ✅ |
| 数据异常 | 交割单缺失 / 解析失败 | ❌（固定） |

告警只是"提示"，**不等于**干预。是否干预由规则决定（见 §6）。

---

## 6. 干预指令状态机

```
生成 pending
  ├─ OCR 通道 → pending_manual（终态，永不推进）
  └─ CSV 通道 → cooling（冷却期内不合并不执行）
        └─ 冷却到期 → validated（重复校验、参数校验）
              ├─ 通过 → executing → done
              ├─ 超时 → expired
              └─ 校验失败 → rejected
  任意状态 + 人工锁 → frozen（一键冻结全部）
  done 后可 → rolled_back（回滚到快照）
```

| 状态 | 含义 | 可转出到 |
|---|---|---|
| `pending` | 刚生成 | `cooling` / `pending_manual` / `frozen` |
| `pending_manual` | OCR 通道，等人工 | **无（终态）** |
| `cooling` | 冷却期 | `validated` / `expired` / `frozen` |
| `validated` | 校验通过 | `executing` / `rejected` / `frozen` |
| `executing` | 执行中 | `done` / `rejected` |
| `done` | 已生效 | `rolled_back` |
| `expired` | 超时未执行 | 无 |
| `rejected` | 校验失败 | 无 |
| `frozen` | 人工锁冻结 | 解锁后回原状态 |
| `rolled_back` | 已回滚 | 无 |

### 6.1 允许 / 禁止的干预类型（红线）

| ✅ 允许 | ❌ 禁止 |
|---|---|
| 修改策略资金分配权重 | 修改买卖逻辑 |
| 启停策略开关 | 修改开平仓条件 |
| 修改风控阈值 | 修改因子表达式 |
| 加入/移出黑名单 | 修改参数网格边界 |
| 调整观察名单折减 | 修改数据源 |

**策略逻辑变更必须**：人工审核 → 完整回测 → 手动发布新版本。系统永不自动改逻辑。

### 6.2 冷却与去重

| 项 | 默认 |
|---|---|
| 冷却期 | 同类干预 1 个交易日内最多 1 次 |
| 去重键 | `(package_id, action_type, target_value)` |
| 超时 | 生成后 4 小时未执行即 `expired` |
| 人工锁 | 全局单开关，一键 `frozen` |

---

## 7. 持久化（sqlite）

```sql
create table interventions (
  id integer primary key autoincrement,
  account_type text not null,        -- sim / live
  package_id text,
  action_type text not null,         -- weight / enable / threshold / blacklist
  target_value text,
  source_channel text not null,      -- csv_export / ocr_screenshot
  status text not null,              -- 见 §6 状态机
  reason text,
  snapshot_path text,                -- 变更前快照
  created_at text, expire_at text,
  executed_at text, rolled_back_at text,
  operator text
);
create index idx_status on interventions(status);
create index idx_dedup on interventions(package_id, action_type, target_value);
```

**每条变更前必须备份快照**，`snapshot_path` 指向 `state/e_snapshots/<ts>/`，支持一键回滚。

---

## 8. API

| 端点 | 方法 | 说明 |
|---|---|---|
| `/api/e/accounts` | GET | 账户列表（sim/live） |
| `/api/e/import` | POST | 上传交割单，返回 `source_channel` 与解析统计 |
| `/api/e/performance` | GET | `?account=sim&range=30d` |
| `/api/e/attribution` | GET | 按策略/标的/通道 |
| `/api/e/alerts` | GET | 告警列表 |
| `/api/e/interventions` | GET/POST | 队列查询 / 人工审批 |
| `/api/e/lock` | POST | 全局人工锁开关 |
| `/api/e/rollback` | POST | `{intervention_id}` 回滚 |

---

## 9. 禁止

1. 禁止 OCR 通道触发任何干预（代码级）
2. 禁止混用 sim / live 数据
3. 禁止生成"修改买卖逻辑"类干预
4. 禁止无快照就执行变更
5. 禁止跳过冷却期直接执行
6. 禁止删除 `interventions` 表记录（只能改状态）
7. 禁止把 `manual_external` 混入策略排名
8. 禁止在 `RAISE-01` 未解决时宣称"自动干预可用"

---

## 10. 验收标准

1. **OCR 死路**：上传一张截图解析成功，生成的记录状态必须是 `pending_manual`，且调用干预接口返回 `None`。
2. **账户隔离**：往 `sim` 导入数据后，`live` 的绩效数字必须不变。
3. **冷却有效**：同一策略 1 交易日内发起两次同类干预，第二次必须被拒。
4. **快照可回滚**：执行一条权重变更后回滚，权重必须回到原值。
5. **锁有效**：开启全局锁后，所有 `pending` 必须停在原地不动。
