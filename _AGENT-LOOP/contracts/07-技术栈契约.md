# 技术栈契约（新工作台 · v1）

> 版本：v1（2026-11-15）
> 定位：**新建工作台**，参考旧工作台（`harness-quant`）的实现，只迁可迁资产，不继承其业务逻辑与历史包袱
> 效力：所有 UI / 后端提示词必须先引用本文；违反本文的产出直接打回

---

## 1. 为什么是"新建"而不是"改造"

旧工作台有 22 个历史页面、1363 行单文件服务端、5 套业务口径混在一起。改造它会不断被旧逻辑拽回去。新建的代价是多写一遍服务骨架，收益是 A–E 五个模块的边界从一开始就是干净的。

**唯一例外**：数据索引层（`data/khquant_index.py`）已经在跑通状态，直接迁，不重写。

---

## 2. 技术栈（硬约束，不得替换）

| 层 | 规定 | 理由 |
|---|---|---|
| HTTP 服务 | **Python 标准库 `http.server`**（`ThreadingHTTPServer` + `BaseHTTPRequestHandler`） | 旧工作台已验证；零依赖；单机单用户不需要 ASGI |
| 路由 | 显式 `ROUTES = {path: file}` 字典 + `route_glob` 兜底 + `do_GET/do_POST` 分支 | 旧工作台用这套跑了一年，抗"同名文件被锁" |
| 页面 | **`ui_v2/pages/*.html` 静态页 + API 驱动**，禁用服务端模板引擎 | 旧代码注释明确"API 驱动静态页，无生成器机制" |
| 样式 | `ui_common.css` 的 CSS 变量 | 禁止页面内硬编码色值 |
| 动画 | `anim_common.css` 现成类 | **禁止自写 `@keyframes`** |
| 脚本 | 原生 JS（无框架、无构建） | 与现有页面一致，不引入 node 工具链 |
| 外壳 | dsh Cordis 插件 `@local/dsh-webui-quant-workbench`（`host.js` spawn + `client.js` iframe） | 已可用 |

**明确不用**：FastAPI / Flask / Jinja2 / React / Vue / Electron / PyQt / Streamlit。

---

## 3. 设计令牌（唯一来源 `ui_common.css`）

| Token | 值 | 用途 |
|---|---|---|
| `--navy` | `#0A2540` | 主文字 / 深色底 |
| `--navy2` | `#185FA5` | 品牌 / 链接 |
| `--gold` | `#D4A843` | 强调 / 警示 |
| `--green` | `#0F6E56` | 安全 / 持仓 |
| `--red` | `#C0392B` | 危险 / 亏损 |
| `--bg` | `#F0F3F8` | 页面底 |
| `--muted` | `#8a94a6` | 次要文字 |
| `--line` | `#e5e9f0` | 边框 / 分隔 |

**★ A 股红涨绿跌是铁律**：收益为正 → `--red`；为负 → `--green`。禁止美式配色。

---

## 4. UI 三铁律（沿用旧规范，新工作台同样适用）

1. **UI 是壳，数据是 API**：页面不含业务计算，所有数值来自 `/api/*`
2. **契约优先，兜底渲染**：接口字段先定，缺数据必须渲染空态（`.lw-empty` + "暂无XX + 说明"），**禁止空白页**
3. **白名单制，枚举动态下发**：下拉/多选项由 API 返回枚举，页面不得写死选项

---

## 5. 新工作台的目录约定

```
新工作台根/
├─ deck/
│  ├─ server.py                # http.server 骨架（参考旧 deck_server.py 瘦身版）
│  ├─ routes.py                # ROUTES / route_glob 登记表
│  ├─ handlers/                # 按模块拆分 handler
│  │  ├─ common.py             # _send_json / 错误包装 / 鉴权
│  │  ├─ base.py               # 底座：池快照、日历、配置
│  │  ├─ a_factors.py
│  │  ├─ b_tdx.py
│  │  ├─ c_pitch.py
│  │  ├─ d_gateway.py
│  │  └─ e_review.py
│  └─ ui/
│     ├─ ui_common.css          # 从旧工作台迁（改品牌名）
│     ├─ anim_common.css        # 迁
│     ├─ nav_common.js          # 迁 + 改菜单
│     └─ pages/
│        ├─ portal.html         # 门户
│        ├─ a_factors.html
│        ├─ b_tdx.html
│        ├─ c_pitch.html
│        ├─ d_gateway.html
│        ├─ e_review.html
│        └─ help.html
├─ engine/                      # 研究栈（独立 venv，7 包冻结）
│  ├─ dsl.py  ops.py  compile.py  metrics.py  stats.py  audit.py
├─ state/                       # 任务包、账本、日志（sqlite + jsonl + parquet）
└─ data/                        # 快照与宽表（只读挂载）
```

---

## 6. API 约定

| 项 | 规定 |
|---|---|
| 前缀 | 一律 `/api/<模块>/<动作>`，如 `/api/b/convert`、`/api/d/score` |
| 返回 | `{"ok": true, ...}` 或 `{"ok": false, "error": "可读中文原因"}` |
| 状态码 | 业务失败用 200 + `ok:false`；只有服务异常才用 5xx |
| 枚举 | 下拉/选项必须由 `GET /api/<模块>/enums` 返回，页面不写死 |
| 大文件 | 结果落 `state/` 下时间戳文件，API 只返回路径 + 摘要（避免响应体过大） |
| 幂等 | 所有写操作必须带 `request_id`，重复提交返回首次结果 |

---

## 7. 可迁移资产清单（这是新建的起点）

### 7.1 直接迁（代码可用，改品牌名即可）

| 资产 | 路径 | 说明 |
|---|---|---|
| khQuant 数据索引 | `data/khquant_index.py` → `KhQuantIndex` | 已跑通，提供 `stats()` / `verify()`；是 A/B 共同的数据底座 |
| 设计令牌 | `deck/ui_common.css` | 8 个 CSS 变量 + 组件类（`.card` `.lw-nav` `.lw-empty` badge） |
| 动画库 | `deck/anim_common.css` | `.anim-hover-lift` `.anim-pulse-ring` 等现成类 |
| 导航脚本 | `deck/nav_common.js` | `.lw-nav` 驱动 |
| 服务骨架 | `deck/deck_server.py` 的 `Handler` + `_send_json` + `_resolve_route` + `ROUTE_GLOB` | 抄结构不抄业务分支 |
| dsh 插件壳 | `@local/dsh-webui-quant-workbench` 的 `host.js` / `client.js` | 改端口、改 `PAGES` 数组即可 |
| UI 规范 | `deck/UI_STANDARD.md` | 作为规范输入，不逐字照搬 |

### 7.2 参考重写（抄形状，不抄实现）

| 资产 | 旧实现 | 新做法 | 为什么不能直接迁 |
|---|---|---|---|
| 回测调用 | `backtest/bt_runner.run_backtest(strategy, topn, stocks, start, end)` | 保留同样参数形状，引擎换成 **khQuant `kh run`** | 旧口径是 backtrader，与 khQuant 不同；我们要的是 kh 口径复核 |
| 因子计算 | `factors/`（1.8M） | 抄算子语义与命名，调度按 A 模块契约重写 | 旧的是"全市场选股"链路，新的是"ETF 池 + 试验账本" |
| 风控规则 | `risk/`（385K） | 只抄"风险映射表"的数据结构 | D 已有 v4 契约，规则完全不同 |
| 五个页面 | `ui_v2/pages/*.html` | 抄布局密度、Tab 结构、空态处理 | 内容按 A–E 重写，且品牌名要换 |

### 7.3 不迁（明确放弃）

| 资产 | 原因 |
|---|---|
| `report/*.py` 页面生成器 | 已被"API 驱动静态页"取代 |
| `deck/dashboard_*.html`（22 个） | 历史包袱，页面语义已过时 |
| `/api/pool` `/api/pitch_v2` `/api/timing` `/api/take_profit` | 绑定旧策略与旧信号结构，新系统字段不同 |
| `/api/sector_research/*` `/api/subj_quant` | 板块研究、主观量化融合，不属于 A–E 五模块 |
| `main.py` 整体调度 | 旧管线一次性跑完，新的是模块化按需触发 |

---

## 8. 未决项协议（RAISE）

**这是本文最重要的机制**：所有待求证项不阻塞开发，但必须在开发碰到的那一刻停下来报警，不许自行假设。

### 8.1 编号清单

| 编号 | 未决项 | 触发时机 | 现在的默认假设 |
|---|---|---|---|
| **RAISE-01** | PTrade 能否导出交割单 CSV | 开发 E 模块数据接入时 | 假设"能导出到本地目录"，若不能则 E 只剩看板 |
| **RAISE-02** | 事件 AI 抓取的数据源 | 开发 D 模块事件录入时 | 一期手工录入，抓取延后 |
| **RAISE-03** | 通达信公式是否支持 `.tni` 导入 | 开发 B 模块输入时 | 仅支持粘贴文本 |
| ~~**RAISE-04**~~ | ~~`kh run` 能否被外部 headless 调用~~ | **✅ 2026-11-15 实测已解决**：`kh.exe run <cfg> --data-root <根> --json --no-open -q`，exit 0，结果目录名即 run_id，详见 `08-契约-B模块.md` §6 | 已实测，不再是假设 |
| **RAISE-05** | 通达信 5 分钟历史能下到多早 | 开发分钟级因子时 | 假设 ≥3 年，实测可能只有 1–3 年 |
| **RAISE-06** | ETF 行业映射（M6）是否存在 | 开发 `scope=industry` 或中性化时 | 假设缺失，功能置灰 |
| **RAISE-07** | ETF 历史规模不可得 | 开发 F_liquid 或规模类因子时 | 用成交额代理 |
| **RAISE-08** | 已清盘 ETF 历史行情 | 构造历史池快照时 | 只建生命周期表，行情标 `missing` |

### 8.2 触发时必须输出的格式

```
⚠ RAISE-03 未决项触发

现象：当前任务需要读取 .tni 二进制格式，但该格式结构未确认
影响：B 模块输入通道无法完成，预计阻塞 0.5 天
选项：
  A. 一期只做文本粘贴，放弃 tni（0 额外工时）
  B. 先写 tni 解析器（+2 天，且需样本文件）
  C. 你提供已解析好的文本样本，我按样本反推
请选择后再继续。在选择之前，我不会自行假设格式。
```

### 8.3 红线

1. 不得"先按假设写完再说"——碰到未决项必须停
2. 不得把未决项写进代码注释就算处理了——必须走 RAISE
3. 不得一次抛出 5 个 RAISE——同一轮最多 2 个，按阻塞强度排序（P0 T-12）

---

## 9. 禁止清单

1. 禁止引入 FastAPI / Flask / Jinja2 / React / Vue / 构建工具
2. 禁止页面内硬编码色值（必须用 CSS 变量）
3. 禁止自写 `@keyframes`
4. 禁止在页面里做业务计算
5. 禁止写死下拉选项（必须 API 下发）
6. 禁止空白页（必须空态）
7. 禁止美式红绿（必须红涨绿跌）
8. 禁止把旧工作台的业务 API 直接搬过来用
9. 禁止在遇到 RAISE 项时自行假设并继续
10. 禁止修改 `ui_common.css` 的令牌值（只能新增组件类）
