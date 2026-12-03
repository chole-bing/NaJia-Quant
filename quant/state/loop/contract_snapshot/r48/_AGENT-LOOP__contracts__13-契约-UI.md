# 契约 · UI 层 v1

> 版本：v1（2026-11-15）
> 依据：`07-技术栈契约.md`（栈、令牌、三铁律）
> 效力：所有页面实现以此为准；本文件不定技术选型，只定**页面与接口**

---

## 1. 页面拓扑（7 屏）

| 路由 | 页面 | 归属模块 | 一句话 |
|---|---|---|---|
| `/` | 门户 | 全局 | 今日状态 + 入口 |
| `/a` | 因子挖掘 | A | 任务包、因子榜、闸门状态 |
| `/b` | 通达信转换 | B | 粘贴公式、解析、回测、差异报告 |
| `/c` | 盘感转策略 | C | 多轮问答、配置预览、渲染代码 |
| `/d` | 风控网关 | D | 信号池、冲突裁决、事件、名单、仓位 |
| `/e` | 绩效复盘 | E | 绩效、归因、告警、干预队列 |
| `/help` | 说明 | 全局 | 术语、数据流、RAISE 清单 |

**导航固定顺序**：门户 → 因子 → 转换 → 盘感 → 风控 → 复盘 → 说明。用 `.lw-nav`，禁止自绘。

---

## 2. 每屏的 API 与组件

### 2.1 门户 `/`

| 区块 | 数据来源 | 组件 |
|---|---|---|
| 品牌条 | 静态 | 数据日 · 决策链 · 择时（小字） |
| 今日摘要 | `/api/portal/summary` | 4 个 KPI 卡（`.card`） |
| 模块入口 | 静态 | 6 张入口卡（A–E + 说明） |
| 系统状态 | `/api/portal/health` | 状态点（`.anim-pulse-ring`，绿正常/琥珀预警） |

**空态**：无数据时每张卡显示"暂无任务 + 去创建"。

### 2.2 因子挖掘 `/a`

| 区块 | API |
|---|---|
| 任务包列表 | `GET /api/a/packages` |
| 因子榜（当前包） | `GET /api/a/leaderboard?package_id=` |
| 闸门状态 | `GET /api/a/gate?package_id=` |
| 变异谱系 | `GET /api/a/lineage?package_id=` |
| 预算余量 | `GET /api/a/budget?package_id=` |
| 新建任务 | `POST /api/a/tasks` |

组件：Tab（任务包 / 因子榜 / 闸门 / 谱系）；因子表格用 `tabular-nums`；正收益红、负收益绿。

### 2.3 通达信转换 `/b`

| 区块 | API |
|---|---|
| 函数白名单展示 | `GET /api/b/enums` |
| 粘贴 + 解析 | `POST /api/b/parse` |
| 转换 + 回测 | `POST /api/b/convert` |
| 口径差异报告 | `GET /api/b/diff?package_id=` |
| 历史包 | `GET /api/b/packages` |

组件：左侧文本框（等宽字体）+ 右侧解析结果（AST 摘要 / 命中函数 / 被拒函数）；被拒函数用红色 badge。

### 2.4 盘感转策略 `/c`

| 区块 | API |
|---|---|
| 类型选择 | `GET /api/c/enums` |
| 加载模板 | `GET /api/c/template?type=` |
| 逐轮作答 | `POST /api/c/answer` |
| 完成出包 | `POST /api/c/finalize` |
| 草稿模式 | `POST /api/c/draft/run`（开关控制可见性） |

组件：**对话式单列表单**（一次只显示一个问题 + 解释 + 选项）；顶部进度条；底部"上一个/跳过"。

**草稿模式开启时**，页面顶部必须挂一条黄色警示条："自由草稿：不可自动下发，仅供人工参考"。

### 2.5 风控网关 `/d`

| 区块 | API |
|---|---|
| 信号池 | `GET /api/d/signals` |
| 冲突队列 / 裁决 | `GET /api/d/conflicts`、`POST /api/d/conflicts/resolve` |
| 事件台账 | `GET /api/d/events`、`POST /api/d/events` |
| 名单管理 | `GET/POST /api/d/lists` |
| 参数面板 | `GET/POST /api/d/config` |
| 指令预览 | `GET /api/d/orders` |

组件：参数面板按 `06` §9 的四组（冲突/事件/名单/仓位），每项标注【名称、类型、范围、默认、说明】；事件录入用表格 + 弹窗。

### 2.6 绩效复盘 `/e`

| 区块 | API |
|---|---|
| 账户切换 | `GET /api/e/accounts` |
| 交割单导入 | `POST /api/e/import` |
| 绩效曲线 | `GET /api/e/performance` |
| 归因 | `GET /api/e/attribution` |
| 告警 | `GET /api/e/alerts` |
| 干预队列 | `GET /api/e/interventions`、`POST /api/e/interventions` |
| 全局锁 | `POST /api/e/lock` |

组件：曲线用内联 SVG（禁引外部图表库）；干预队列每行带状态 badge（见 §4）。

### 2.7 说明 `/help`

折叠区（`<details>`）：
- 术语表
- 数据流图（内联 SVG）
- **RAISE 未决清单**（当前 8 条，标状态）
- 变更日志

---

## 3. 统一交互规则

| 规则 | 内容 |
|---|---|
| 加载 | 超过 800ms 显示骨架屏，不许白屏 |
| 失败 | `ok:false` 时显示 `error` 原文 + 重试按钮 |
| 空态 | 必须 `.lw-empty` + "暂无XX + 一句怎么办" |
| 枚举 | 一律 API 下发，页面不写死 |
| 计算 | 页面**不做任何业务计算**，只格式化 |
| 数字 | 千分位；百分比 2 位；金额保留 2 位 |
| 颜色 | 正红负绿（`--red` / `--green`），**禁美式** |
| 动画 | 只用 `anim_common.css` 现成类，禁自写 keyframes |
| 色值 | 只用 CSS 变量，禁硬编码 |

---

## 4. 状态徽章（全站统一）

| 场景 | 徽章 |
|---|---|
| 包状态 | `draft` 灰 / `official` 绿 / `failed` 红 |
| 闸门 | 8 项（Q1–Q8）各一个点：pass 绿 / fail 红 |
| 干预队列 | `pending` 灰 / `cooling` 琥珀 / `executing` 蓝 / `done` 绿 / `expired` 灰 / `rejected` 红 / `pending_manual` 黄 / `frozen` 深灰 |
| 数据源 | `csv_export` 绿 / `ocr_screenshot` 黄（带"仅供参考"） |

---

## 5. 禁止

1. 禁止页面内硬编码色值
2. 禁止自写 `@keyframes`
3. 禁止页面做业务计算
4. 禁止写死下拉选项
5. 禁止空白页
6. 禁止美式红绿
7. 禁止引入外部图表库 / 前端框架
8. 禁止在 `/c` 页面隐藏"草稿模式"警示条
9. 禁止在 `/e` 页面把 `pending_manual` 显示成可执行
10. 禁止 `draft` 包在 `/d` 页面显示为可选信号

---

## 6. 验收标准

1. **令牌一致**：全文搜索 `#` 开头的颜色值，只允许出现在 `ui_common.css`。
2. **空态齐全**：把 API 全部返回 `{ok:true, items:[]}`，7 个页面都必须显示空态，不许白屏。
3. **枚举动态**：`/api/b/enums` 里删掉一个函数，`/b` 页面的白名单展示同步变化（无需改前端）。
4. **草稿警示**：开启草稿模式后，`/c` 顶部必须出现黄色警示条。
5. **状态色正确**：模拟一条 `+5%` 与 `-5%` 的记录，前者红、后者绿。
