# 契约 · C 模块（自然语言盘感 → 策略）v1

> 版本：v1（2026-11-15）
> 效力：C 模块实现以此为准

---

## 1. 定位与边界

| 项 | 规定 |
|---|---|
| 定位 | **策略配置翻译工厂**：把模糊的交易想法，翻译成标准化、可回测的配置 |
| 输入 | **文字**（一期不做语音，`C3` 已确认） |
| 输出 | `config_json` + 模板渲染出的策略代码 + 实例包 + `buy` 信号 |
| 不做 | 不预测行情、不美化用户逻辑、不脑补缺失条件、不自由生成代码（标准模式） |

**发现用户逻辑矛盾时直接指出，不顺着写。**

---

## 2. 双模式隔离（最重要的一条）

| 项 | 标准模板模式（默认） | 自由草稿模式（隔离） |
|---|---|---|
| 开关 | 默认开启 | **单独开关，默认关闭** |
| 输入 | 从枚举里选 | 自由描述，可生成自定义代码 |
| 产出 | `config_json` → 模板渲染 | 自定义代码 |
| 包等级 | `official`（闸门齐全时）/ `draft` | **只能 `draft`** |
| 能否进 D | 能 | **禁止**（代码级拦截） |
| 用途 | 正式链路 | 本地回测 + 人工复制 |
| 归因 | 正常 | 标 `manual_external`（`C4` 已确认） |

**代码级拦截**：`draft` 包的 signal 进入 D 时，D 返回 `reject`，`reason_code=not_official`。

---

## 3. 模板驱动：主干不许有 if-else

### 3.1 引擎主干只做四件事

```
1. 读 enums（策略类型列表）
2. 按 type 加载 <type>.yaml 模板
3. 按模板顺序逐个提问、收集答案
4. 收集齐 → 渲染 config_json → 校验 → 产包
```

**主干里不允许出现**：`if type == "timing"` / `elif type == "selection"` / 任何针对具体类型的逻辑分支。

### 3.2 模板文件（`templates/<type>.yaml`）

```yaml
type: timing
label: 单标的择时
version: 1
signal_type: timing
questions:
  - key: symbol
    label: 交易标的
    type: enum_api          # 从 /api/c/enums?field=pool 取
    required: true
    explain: 你要交易的那只 ETF，一次只做一只。
  - key: entry_rule
    label: 买入条件
    type: enum
    options: [cross_ma, cross_rsi, ma_trend, factor_score]
    required: true
    explain: 什么情况下买。金叉就是短均线上穿长均线。
  - key: fast_window
    label: 短周期
    type: enum
    options: [3, 5, 10, 20]
    default: 5
    show_if: {entry_rule: [cross_ma, ma_trend]}
    explain: 短均线用几天。数字越小越灵敏，也越容易假信号。
  - key: exit_rule
    label: 卖出条件
    type: enum
    options: [cross_back, stop_loss, take_profit]
    required: true
  - key: stop_loss_pct
    label: 止损比例
    type: float
    range: [0.01, 0.20]
    default: 0.05
    show_if: {exit_rule: [stop_loss]}
    explain: 亏到这个比例就卖。5% 表示跌 5% 就走。
```

**`show_if` 是模板层的条件渲染，不是代码层 if-else** —— 引擎只负责"按字段读配置"，具体哪个字段该显不显，由模板自己声明。

### 3.3 一期两个模板

| type | label | signal_type |
|---|---|---|
| `timing` | 单标的择时 | `timing` |
| `selection` | 标的池选股 | `selection` |

新增类型 = 新增一个 yaml，**不改代码**。

---

## 4. 问答协议

| 规则 | 内容 |
|---|---|
| 节奏 | **一轮一个问题**，不许一次抛 5 个 |
| 解释 | 每个问题必须带 `explain`（大白话，不用术语） |
| 选项 | 必须给选项，不给开放题（除非模板声明 `type: text`） |
| 默认值 | 必须给默认值，用户可回车跳过 |
| 回退 | 用户说"上一个"能退回上一题 |
| 记录 | 全程写 `state/c_talks/<package_id>.jsonl`，一行一轮 |
| 完成判定 | 所有 `required` 字段有值即完成，不许多问 |

---

## 5. config_json（C 模块的规范产物）

```json
{
  "type": "timing",
  "signal_type": "timing",
  "symbol": "510300.SH",
  "entry_rule": "cross_ma",
  "fast_window": 5,
  "slow_window": 20,
  "exit_rule": "cross_back",
  "stop_loss_pct": 0.05,
  "template_version": 1,
  "answers_raw": [ {"key":"symbol","value":"510300.SH","round":1} ],
  "created_at": "2026-11-15T13:00:00+08:00"
}
```

**可复现要求**：同一 `config_json` + 同一 `template_version` → 渲染出的策略代码**逐字节一致**。

渲染器不得引入：时间戳、随机数、字典遍历顺序依赖、绝对路径。

---

## 6. 自由草稿模式的隔离细节

| 项 | 规定 |
|---|---|
| 产出包 | `package_rank=draft`，`gate_report` 全部 `not_applicable` |
| 接口 | 只能调 `/api/c/draft/*`，**不得调 `/api/c/convert`** |
| 进 D | 代码级拒绝 |
| 下单 | 不得写 `order` 表，只能出"人工参考"清单 |
| 归因 | E 模块统计时标 `manual_external`，**不参与自动干预** |
| 免责 | 页面上必须显示"此包不可自动下发，仅供人工参考" |

---

## 7. API

| 端点 | 方法 | 入参 | 出参 |
|---|---|---|---|
| `/api/c/enums` | GET | — | `{ok, types:[{key,label}], pool:[...]}` |
| `/api/c/template` | GET | `?type=timing` | `{ok, questions:[...]}` |
| `/api/c/answer` | POST | `{session_id, key, value}` | `{ok, next_question, done}` |
| `/api/c/finalize` | POST | `{session_id}` | `{ok, package_id, config_json}` |
| `/api/c/draft/run` | POST | `{text}` | `{ok, package_id}`（草稿模式专用） |
| `/api/c/sessions` | GET | — | 会话列表 |

---

## 8. 输出物

| 产物 | 位置 |
|---|---|
| 实例包 | `state/c_packages/P*.json` |
| 会话日志 | `state/c_talks/<package_id>.jsonl` |
| 渲染代码 | `state/c_code/<package_id>.py`（只读，供人工审阅） |
| 回测结果 | `backtest_run_id` |

---

## 9. 禁止

1. 禁止在引擎主干写类型判断分支
2. 禁止自由生成代码进正式链路
3. 禁止一次抛多个问题
4. 禁止不带解释的提问
5. 禁止脑补用户没说的条件（缺就再问）
6. 禁止渲染结果含时间戳/随机数
7. 禁止 `draft` 包写 `order` 表
8. 禁止把用户原话直接当参数（必须映射到枚举）
9. 禁止语音输入（一期）
10. 禁止在 `config_json` 里塞未在模板声明的字段

---

## 10. 验收标准

1. **无 if-else**：删掉 `templates/timing.yaml`，系统应报"模板不存在"，而不是走某个分支。
2. **可复现**：同一 `config_json` 渲染两次，文件 hash 一致。
3. **隔离有效**：草稿模式产出的包，手动塞进 D 的入口，必须被拒。
4. **一问一答**：连续 5 轮提问，每轮只出现 1 个问题。
5. **扩展不改码**：新增 `templates/rotation.yaml` 后，`/api/c/enums` 自动多出一项，代码零改动。
