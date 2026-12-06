# 纳佳量化工作台 · 半成品快照说明

> **版本标记：`v0.2 开发中 / 半成品快照`**
> **快照日期：2026-12-06**
> 本文件是**当前进度快照**，不是完工交付文档。请按"看进度 + 看风险 + 跑通已有的部分"来阅读。

---

## 1. 项目信息 + 重要声明（请先读这一段）

| 项 | 内容 |
|---|---|
| 项目名称 | 纳佳量化工作台 |
| 版本标记 | `v0.2 开发中 / 半成品快照` |
| 快照日期 | 2026-12-06 |
| 文档性质 | 进度快照 + 风险透明 + 后续计划 + 现有部分运行说明 |
| 阅读对象 | 内部技术协作方（可读取命令、配置字段、模块路径） |

### ⚠ 重点提示（避免预期错位）

1. **本版本是开发预览版，不是最终交付版本。** 存在未完成功能、不稳定点、潜在变更。
2. **接口、配置、架构都可能调整。** 当前接口未定版，不建议基于它做二次集成或长期依赖。
3. **自动化自检全绿 ≠ 产品全部可用。** 当前自检覆盖的是"账本一致性与关键链路"，不等于业务闭环已稳定（详见第 11 节）。
4. **当前仅供内部测试，禁止对外公开配置与密钥；禁止投入正式业务或实盘使用。**

### 对接与同步机制

- 采用**固定窗口同步**：每完成一个里程碑组织一次进度评审，平时以快照文档同步。
- 正式交付时间**待范围冻结后书面确认**，本快照不承诺具体日期。

### 需求变更说明

- 任何需求变更须**以书面形式提出并确认**。
- 变更可能导致**范围、工期、架构**三者随之调整；确认后需重新评估，不在原快照上叠加承诺。

---

## 2. 项目目标

**一句话目标**：把 ETF / 量化策略研究从"数据准备 → 因子挖掘 → 公式转译 → 策略生成 → 风控下单 → 绩效复盘 → 验收看板"串成一条**可追溯、可回读**的研发流水线；当前状态是**链路局部打通、尚未形成稳定闭环**。

### ✅ 计划能力清单（最终要做到）

| 编号 | 能力 | 说明 |
|---|---|---|
| G1 | 数据地基 | ETF 清单与日线数据落盘，按训练/测试切分，跨境标的彻底剔除 |
| G2 | 因子挖掘 | 假设生成 → DSL 表达 → 闸门校验 → 出包，全程留痕 |
| G3 | 公式转译 | 通达信公式解析 → DSL → 真实公式对拍 → 出包 |
| G4 | 策略生成 | 大白话描述 → 策略草案 → 校验 → 出包 |
| G5 | 风控下单 | 信号 → 仓位 → 指令表，模拟账户与实盘通道严格隔离 |
| G6 | 绩效复盘 | 成交 → 健康度 → 干预建议 → 审批回喂，人工锁可控 |
| G7 | 验收看板 | 七屏看板 + 自动化探针，红黄绿可查 |
| G8 | AI 层解耦 | LLM 通道独立成组件，与业务逻辑分离 |

### 🟡 当前已实现能力（本快照里真的能跑）

> 判据：**以自动化探针实跑为准**，不按文件存在或文档声明认定。
> 本快照实测：`preflight` 退出码 0；`run_probes` 退出码 0，**38 条探针全部 GREEN**。

| 能力 | 现状 | 入口（详见第 5 节） |
|---|---|---|
| 开机自检 | 可用，三态判定（0 全绿 / 1 红 / 2 无法判定） | `preflight.py` |
| 自动化探针 | 38 条，全 GREEN | `run_probes.py` |
| 看板服务 | 可启动、可访问，独立应用窗口 | `start_board.bat` |
| 模拟账户账本 | 可读、真值自洽 | `quant/e/e.db` |
| 绩效复盘主流程 | 可用（含夹具自测路径） | `python -m e.run_daily` |
| 绩效模块自检 | 可用，退出码 0 才算过 | `python -m e.selftest` |
| 公式转译批量链 | 部分可用：已有 7 条命令可跑、包校验 11 项 + 自检 16 项 | `python -m b.batch` |
| 策略构建落盘点 | 可用，14 项自检 | `python -m c.build` |
| LLM 通道 | 可用（当前固定单一模型，见第 4 节临时选型） | `quant/llm/` |

### ❌ 尚未实现 / 待开发功能清单

| 项 | 状态 | 说明 |
|---|---|---|
| AI 层接线与解耦 | 未开始 | `llm/` 通道已建但无业务调用方（全仓仅自身 import），先接线再抽独立组件 |
| 接口稳定化 | 未开始 | 当前接口未定版，破坏性变更不做兼容承诺 |
| 依赖标准化 | 进行中 | 尚无统一依赖声明与锁定文件，详见第 4、10 节 |
| 路径 / 脚本归一 | 未开始 | 文档中部分脚本路径与实际路径不一致，详见第 9 节 |
| 实盘通道 | 未开放 | 未配置时直接报错，不会静默降级为人工模式 |
| 完整业务闭环 | 未达成 | 各模块局部打通，端到端闭环尚未验收 |

---

## 3. 当前架构说明（详解）

> 本节是**半成品架构快照**，不是设计说明书。所有状态标注均按"命令 + 产物 + 文档"三者佐证；未齐者标"开发中"。
> 图中：**实线 = 已打通并有自检证据**，**虚线 = 未联调 / 占位 / 外部依赖**；节点**绿=已完成、黄=开发中、红=待搭建/未打通**。

### 3.0 图例与读图约定

| 视觉元素 | 含义 |
|---|---|
| 🟩 绿节点 / `classDef done` | 已完成：有可跑自检命令、有落盘产物、有文档声明 |
| 🟨 黄节点 / `classDef wip` | 开发中：有部分实现，但三者佐证未齐 |
| 🟥 红节点 / `classDef todo` | 待搭建 / 未打通 / 明确阻塞 |
| 实线箭头 `-->` | 已打通的调用或数据流 |
| 虚线箭头 `-.->` | 未联调 / 占位 / 外部依赖 |
| 虚线框 `subgraph EXT` | 外部依赖，不在本项目代码内 |

**状态判据（三者齐全才算已完成）**：① 有可跑的 `selftest`/`probe` 命令；② 有落盘产物（文件/表/接口响应）；③ 有文档声明（`README.md` / `HANDOFF` / `BOUNDARY` 等）。

---

### 3.1 分层架构总览（入口图）

> **读图说明**：本项目自下而上分五层。数据层提供行情与账本地基；引擎层提供 DSL、回测、闸门等通用能力；业务层是 b/c/d/e 四条生产线；接口层是看板与 API；验收层是探针与账本。**注意引擎层到业务层、业务层之间的虚线**：那就是当前未打通的部分，不要当成已完成。`llm/` 是"已建通道但未接线"的典型——有代码、无业务调用方。

```mermaid
flowchart TB
    subgraph L5["验收层 · accept/ + scripts/probes/"]
        ACC["accept/<br/>闸门与验收<br/>🟩 已完成"]
        PROBE["scripts/probes/<br/>38 条探针<br/>🟩 已完成"]
    end
    subgraph L4["接口层 · ui/"]
        UI["ui/<br/>看板服务+API<br/>🟩 已完成"]
    end
    subgraph L3["业务层 · b/ c/ d/ e/"]
        B["b/<br/>公式转译<br/>🟨 开发中"]
        C["c/<br/>策略生成<br/>🟨 开发中"]
        D["d/<br/>风控下单<br/>🟨 开发中"]
        E["e/<br/>绩效复盘<br/>🟩 已完成"]
    end
    subgraph L2["引擎层 · engine/ + llm/"]
        ENG["engine/<br/>DSL·回测·闸门<br/>🟩 已完成"]
        LLM["llm/<br/>LLM通道<br/>🟨 开发中"]
    end
    subgraph L1["数据层 · data/ + state/"]
        DATA["data/<br/>行情地基<br/>🟩 已完成"]
        STATE["state/loop/<br/>状态账本<br/>🟩 内部件"]
    end

    DATA --> B
    DATA --> C
    DATA --> D
    B --> ENG
    C --> ENG
    ENG -.->|"未打通"| D
    D -.->|"产物待补列"| E
    E -.->|"建议回喂待验收"| D
    LLM -.->|"通道已建，尚未接线"| B
    LLM -.->|"通道已建，尚未接线"| C
    B --> UI
    C --> UI
    D --> UI
    E --> UI
    UI --> ACC
    ACC --> PROBE
    PROBE --> STATE

    classDef done fill:#d4f4d4,stroke:#2d7d2d,color:#1b5e1b;
    classDef wip fill:#fff3cd,stroke:#b8860b,color:#7a5c00;
    classDef todo fill:#f8d7da,stroke:#a71d2a,color:#8b1a1a;
    class ACC,PROBE,UI,E,ENG,DATA,STATE done;
    class B,C,D,LLM wip;
```

**W0–W8 业务窗口映射到分层图**：

| 窗口 | 职责 | 对应模块（层） | 状态 |
|---|---|---|---|
| W0 主控 | 调度室 | `scripts/` + `state/loop/`（验收层） | 🟩 |
| W1 数据 | 出 4 个 parquet | `d/` + `data/`（数据层） | 🟩 |
| W2 挖掘 | 因子挖掘出包 | `b/` + `engine/`（业务+引擎） | 🟨 |
| W3 转换 | 通达信公式→策略 | `b/`（业务层） | 🟨 |
| W4 盘感 | 大白话→策略 | `c/` + `llm/`（业务+引擎） | 🟨 |
| W5 风控 | 信号→仓位→指令表 | `d/gate/`（业务层） | 🟨 |
| W6 复盘 | 绩效+健康度 | `e/`（业务层） | 🟩 |
| W7 界面 | 7 个页面 | `ui/`（接口层） | 🟩 |
| W8 验收 | 38 条检查 | `accept/` + `scripts/probes/`（验收层） | 🟩 |

> 映射依据：`交付包/00-先看这个.md` 的窗口职责表；状态依据见第 3.6 节证据表。

---

### 3.2 数据流图（数据从哪来、到哪去）

> **读图说明**：三条主线——① 行情数据从外部数据源进入 `d/`，落到 `data/*.parquet`，供 `b/c/engine` 使用；② 策略包从 `b/c` 产出，经 `engine` 闸门，写入 `c/packages/`、`b/packages/`；③ 订单与成交从 `d/gate` 流向 `e/`，落 `e/e.db`，再看板呈现。**产物目录是数据流终点**，不参与计算。虚线表示尚未打通或外部依赖。

```mermaid
flowchart LR
    subgraph EXT["外部依赖（不在本项目内）"]
        SRC["行情数据源<br/>腾讯/新浪/通达信等"]
        KH["kh.exe<br/>外部回测器"]
        DSH["DSH 壳 / 浏览器"]
    end

    SRC -.-> D
    D["d/<br/>采集与因子 🟨"] -->|"etf_list/etf_daily"| DATA["data/*.parquet<br/>行情地基 🟩"]
    DATA --> B["b/<br/>公式转译 🟨"]
    DATA --> C["c/<br/>策略生成 🟨"]
    DATA --> ENG["engine/<br/>回测闸门 🟩"]

    B -->|"translate/emit_kh"| BP["b/packages/<br/>公式包 🟩 产物"]
    C -->|"build.py"| CP["c/packages/<br/>策略包 🟩 产物"]
    B -.->|"run_kh 调用"| KH
    C -.->|"run_kh 调用"| KH
    KH -.->|"回测结果"| B

    ENG -->|"gate/评分"| SCORE["d/gate/score.py<br/>信号评分 🟨"]
    SCORE --> ORDERS["d/out/orders_*.csv<br/>指令表 🟨 产物"]
    ORDERS -.->|"缺 side 等列"| E["e/<br/>绩效复盘 🟩"]
    E -->|"health_report.json"| EOUT["e/out/<br/>复盘产物 🟩"]
    E -.->|"interventions 待验收"| D

    EOUT --> UI["ui/<br/>看板 🟩"]
    DATA --> UI
    BP --> UI
    CP --> UI
    UI -.->|"iframe 嵌入"| DSH

    UI --> ACC["accept/ 验收 🟩"]
    ACC --> LEDGER["state/loop/<br/>账本 🟩"]

    classDef done fill:#d4f4d4,stroke:#2d7d2d,color:#1b5e1b;
    classDef wip fill:#fff3cd,stroke:#b8860b,color:#7a5c00;
    classDef ext fill:#f8d7da,stroke:#a71d2a,color:#8b1a1a;
    class DATA,BP,CP,EOUT,ENG,E,UI,ACC,LEDGER done;
    class D,B,C,SCORE,ORDERS wip;
    class SRC,KH,DSH ext;
```

**关键产物落点（数据流终点）**：

| 产物 | 生产者 | 消费者 | 状态 |
|---|---|---|---|
| `data/etf_list.parquet` 等 4 个 parquet | `d/` 采集 | `b/c/engine/ui` | 🟩 |
| `b/packages/*/04_strategy.py` | `b/translate/emit_kh.py` | 看板、`b/verify` | 🟩 产物 |
| `c/packages/*/strategy.py` | `c/build.py` | 看板、`c/verify` | 🟩 产物 |
| `d/out/orders_*.csv` | `d/gate/orders.py` | `e/ingest` | 🟨 缺列 |
| `d/out/f_daily.parquet` / `alerts_*.json` | `d/f/` | `e/metrics`、看板 | 🟩 |
| `e/out/health_report*.json` | `e/metrics/health.py` | `d/`（待验收）、看板 | 🟩 |
| `e/e.db`（8 张表） | `e/store.py` | `e/`、`accept/` | 🟩 |
| `state/loop/*.json` | `scripts/` | `accept/`、`ui/` | 🟩 内部件 |

> 证据：`d/out/`、`e/out/`、`b/packages/`、`c/packages/` 目录实存；`CREATE TABLE` 8 张表见 `e/*.py`；`d/sources/` 35 个数据源适配器、`ui/api/` 40 个适配器经代码清点。

---

### 3.3 调用依赖图（谁调谁）

> **读图说明**：这张图只看**代码级 import 依赖**，不看数据流。箭头方向 = 调用方指向被调方。**注意 `c/` 内部对 `c.w4`、`c.render`、`c.slots` 的引用密集**，说明 W4 生产线是 `c/` 的核心；`e/` 内部依赖高度自洽（8 处 `from e.config import CFG`），这是它状态为🟩的重要佐证。**`llm/` 目前只有自身 `import`（全仓仅 `llm/__init__.py` 引用），没有任何业务模块代码调用它**——即"通道已建、尚未接线"，这是"模块存在 ≠ 已接线"的实例。

```mermaid
flowchart LR
    subgraph BMOD["b/ 公式转译 🟨"]
        B_BATCH["b/batch.py"]
        B_PARSER["b/parser/*<br/>tokenize/strip/funcs"]
        B_TRANS["b/translate/emit_kh.py"]
        B_VERIFY["b/verify/*<br/>compare/run_kh"]
    end
    subgraph CMOD["c/ 策略生成 🟨"]
        C_BUILD["c/build.py"]
        C_SLOTS["c/slots/*<br/>schema/extract/gap"]
        C_RENDER["c/render/render.py"]
        C_W4["c/w4/*<br/>session/run_kh_c"]
        C_VERIFY["c/verify/*<br/>q12/q8_trace"]
    end
    subgraph DMOD["d/ 风控 🟨"]
        D_PIPE["d/pipeline.py"]
        D_GATE["d/gate/*<br/>score/orders/broker"]
        D_SOURCES["d/sources/*<br/>30+ 数据源"]
    end
    subgraph EMOD["e/ 复盘 🟩"]
        E_RUN["e/run_daily.py"]
        E_INGEST["e/ingest/*<br/>csv/dedup/ocr/paper"]
        E_METRICS["e/metrics/*<br/>perf/health/attribution"]
        E_INTER["e/intervene/*<br/>queue/rules/apply"]
        E_STORE["e/store.py + e.db"]
    end
    ENGMod["engine/*<br/>runner/dsl/gates 🟩"]
    LLMMod["llm/client.py<br/>🟨 未接线"]

    B_BATCH --> B_PARSER
    B_BATCH --> B_TRANS
    B_BATCH --> B_VERIFY
    B_VERIFY --> B_TRANS
    C_BUILD --> C_SLOTS
    C_BUILD --> C_RENDER
    C_BUILD --> C_W4
    C_W4 --> C_RENDER
    C_W4 --> C_SLOTS
    C_W4 --> C_VERIFY
    D_PIPE --> D_SOURCES
    D_PIPE --> D_GATE
    E_RUN --> E_INGEST
    E_RUN --> E_METRICS
    E_RUN --> E_INTER
    E_METRICS --> E_STORE
    E_INTER --> E_STORE
    E_INGEST --> E_STORE

    B_PARSER -.->|"函数语义参考"| ENGMod
    C_RENDER -.->|"DSL 渲染"| ENGMod
    LLMMod -.->|"无代码调用方（待接线）"| C_W4
    LLMMod -.->|"无代码调用方（待接线）"| B_BATCH
    D_GATE -.->|"信号来源未打通"| ENGMod
    E_RUN -.->|"orders 缺列"| D_GATE

    classDef done fill:#d4f4d4,stroke:#2d7d2d,color:#1b5e1b;
    classDef wip fill:#fff3cd,stroke:#b8860b,color:#7a5c00;
    class EMOD,ENGMod,E_RUN,E_INGEST,E_METRICS,E_INTER,E_STORE done;
    class BMOD,CMOD,DMOD,LLMMod,B_BATCH,B_PARSER,B_TRANS,B_VERIFY,C_BUILD,C_SLOTS,C_RENDER,C_W4,C_VERIFY,D_PIPE,D_GATE,D_SOURCES wip;
```

> 证据：跨模块 `from b/c/d/e/engine import ...` 的 import 语句扫描结果（见第 3.9 节证据表第 E5 条）。

---

### 3.4 时序图（一条完整业务流程：风控下单 + 复盘）

> **读图说明**：这是项目里**唯一试图贯穿"信号→仓位→指令→成交→复盘→回喂"的完整链路**，也是当前**最不通畅**的一条。按时间顺序读：前 4 步（数据/因子/信号/指令）部分打通；第 5 步指令表供给 `e/` **缺列**；第 6 步复盘已完成；第 7 步干预回喂**待验收**。**这条虚线链路就是"半成品"的真实含义。**

```mermaid
sequenceDiagram
    participant DATA as data/ 🟩
    participant D as d/ 风控 🟨
    participant E as e/ 复盘 🟩
    participant UI as ui/ 看板 🟩
    participant ACC as accept/ 🟩

    Note over DATA,D: 阶段1-2：数据与因子（部分打通）
    DATA->>D: etf_daily.parquet / f_daily.parquet
    D->>D: d/f/compute.py 算因子与宽度

    Note over D: 阶段3-4：评分与下单（开发中）
    D->>D: d/gate/score.py 信号评分
    D->>D: d/gate/broker.py 仓位与通道判断
    D->>D: d/gate/orders.py 生成指令表
    D-->>D: 落盘 d/out/orders_*.csv

    Note over D,E: 阶段5：指令供给复盘（虚线=缺列）
    D--xE: orders_*.csv 缺 side/strategy_id/s0/s_final
    Note right of E: 按 buy 推断并标 side_inferred<br/>第2节降级为F层摘要

    Note over E: 阶段6：复盘（已完成）
    E->>E: e/ingest/dedup.py 去重
    E->>E: e/metrics/perf.py 算绩效
    E->>E: e/metrics/health.py 判健康度
    E->>E: e/intervene/queue.py 生成干预建议
    E-->>E: 落盘 e/out/health_report.json

    E->>UI: health_report 供看板读取

    Note over E,D: 阶段7：干预回喂（虚线=待验收）
    E--xD: interventions 建议回喂风控

    UI->>ACC: 看板数据供探针校验
    ACC-->>UI: 38 条探针结论
```

> 证据：`d/out/orders_*.csv` 缺列见 `quant/e/README.md`「已知缺口」；回喂待验收见 `engine → d` 未打通标注。

---

### 3.5 模块内部详解（逐模块，按模块定制）

> 每个模块的章节结构按其实际特点定制，不强行统一。每章含：职责、内部功能图、子模块表、关键文件表（穷举正式 `.py`，排除 `_bak`/`test`/`selftest`/自动生成产物）、出入口、状态与证据。

#### 3.5.1 `data/` 行情数据地基 🟩

**职责**：ETF 清单、日线数据落盘、训练/测试切分、跨境标的剔除。是整个系统的数据地基。

**内部功能图**：

```mermaid
flowchart LR
    RAW["原始数据<br/>外部采集"] --> ETL["清洗与合并 🟩"]
    ETL --> LIST["etf_list.parquet 🟩"]
    ETL --> DAILY["etf_daily.parquet 🟩<br/>训练段 712,503 行"]
    DAILY --> SPLIT["_split.yaml 切分点<br/>2023-12-29 🟩"]
    SPLIT --> TRAIN["训练段 🟩"]
    SPLIT --> TEST["_test/测试段 🟩"]
    ETL --> GUARD["跨境标的剔除 🟩"]
    GUARD --> LIST
```

**读图说明**：`data/` 是纯数据目录，没有 `.py` 代码——处理逻辑在 `d/` 与 `scripts/` 里。图上节点是**数据产物**不是代码模块。跨境标的是"彻底删除"不是过滤（宪法第 4 条）。

**子模块 / 产物表**：

| 子项 | 职责 | 状态 |
|---|---|---|
| `etf_list.parquet` | ETF 清单（1,640 行） | 🟩 |
| `etf_daily.parquet` | 训练段日线（712,503 行） | 🟩 |
| `_test/etf_daily_test.parquet` | 测试段日线（819,295 行） | 🟩 |
| `_split.yaml` | 训练/测试切分点 | 🟩 |
| `_manifest_*.json` | 数据清单与校验 | 🟩 |

**关键文件表**：`data/` 目录无 `.py` 文件（纯数据）。处理脚本在 `scripts/p1_*`、`scripts/make_bars_train.py`、`scripts/rebuild_etf_list_nocross.py`。

**出入口**：入 = 外部行情数据；出 = 4 个 parquet → `b/c/d/engine/ui`。

**状态与证据**：🟩 已完成。证据 = 第 4 节行数基准（1,640 / 1,531,798 / 1.13% / 510300@2026-11-13）+ `scripts/p1_3_verify.py` + `交付包/00-先看这个.md` 第四节。

---

#### 3.5.2 `b/` 公式转译与对拍 🟨

**职责**：通达信公式解析 → DSL → 生成 kh 策略包 → 真实公式对拍验证。

**内部功能图**：

```mermaid
flowchart LR
    FORMULA["通达信公式<br/>（真实输入）"] --> PARSER["parser/<br/>tokenize→strip→funcs 🟨"]
    PARSER --> NORM["lib/normalize.py<br/>归一化 🟨"]
    NORM --> EMIT["translate/emit_kh.py<br/>出包 🟨"]
    EMIT --> PKG["packages/<br/>公式包 🟩 产物"]
    EMIT --> VERIFY["verify/<br/>compare + run_kh 🟨"]
    VERIFY -.->|"调用"| KH["kh.exe 外部回测 🟥外部"]
    BATCH["batch.py<br/>7 条命令入口 🟨"] --> PARSER
    BATCH --> EMIT
    BATCH --> VERIFY
    CHECK["check_pkg.py<br/>11项包校验+16项自检 🟨"] --> PKG
    REGRESS["_regress_w3.py<br/>真实公式回归 9/9 🟨"] --> VERIFY
```

**读图说明**：`parser/` 是三段式（分词→剥壳→函数白名单）；`verify/` 依赖外部 `kh.exe`，这是**外部依赖不是本项目 bug**。`_regress_w3.py` 的 9/9 是对真实公式的回归，比合成样本自检更有说服力。

**子模块表**：

| 子模块 | 职责 | 状态 |
|---|---|---|
| `parser/` | 公式分词、剥壳、函数白名单 | 🟨 |
| `lib/` | 归一化工具 | 🟨 |
| `translate/` | 公式 → kh 策略包 | 🟨 |
| `verify/` | 对拍与真实公式回归 | 🟨 |
| `packages/` | 公式包产物 | 🟩 产物 |
| `batch.py` | 批量命令入口（7 条） | 🟨 |

**关键文件表（穷举正式 `.py`，排除产物包内 `04_strategy.py`）**：

| 文件 | 职责 |
|---|---|
| `b/__init__.py` | 包初始化 |
| `b/_e2e_w3.py` | W3 端到端验证 |
| `b/_regress_w3.py` | 真实公式独立回归（9/9） |
| `b/batch.py` | 批量命令入口 |
| `b/check_compare_window.py` | 对拍窗口检查 |
| `b/check_pkg.py` | 包校验（11 项 + 16 项自检） |
| `b/compare_gap_r36.py` | 对拍差距分析 |
| `b/daily.py` | 日更流程 |
| `b/export_bars.py` | K 线导出 |
| `b/verify_indicator.py` | 指标验证 |
| `b/lib/__init__.py` | lib 初始化 |
| `b/lib/normalize.py` | 归一化 |
| `b/parser/__init__.py` | parser 初始化 |
| `b/parser/funcs.py` | 函数白名单（含 STD ddof 未实测项） |
| `b/parser/strip.py` | 剥壳 |
| `b/parser/tokenize.py` | 分词 |
| `b/translate/__init__.py` | translate 初始化 |
| `b/translate/emit_kh.py` | 出包 |
| `b/verify/__init__.py` | verify 初始化 |
| `b/verify/compare.py` | 对拍 |
| `b/verify/run_kh.py` | 调 kh 回测 |

> 排除：`b/packages/*/04_strategy.py`、`b/work/*/04_strategy.py`（自动生成产物，不是功能代码）。

**出入口**：入 = 通达信公式 + `data/*.parquet`；出 = `b/packages/` 公式包 → `ui/`。

**状态与证据**：🟨 开发中。证据 = `b/README.md`「待裁项」两条（对拍窗口越界、STD ddof 未实测）+ `_regress_w3.py` 9/9 + `check_pkg.py` 11+16 + `交付包/00-先看这个.md` 第三之二节。

---

#### 3.5.3 `c/` 策略生成 🟨

**职责**：大白话 → 槽位抽取 → 策略渲染 → 参数扫描 → 出包 → 校验。

**内部功能图**：

```mermaid
flowchart LR
    TEXT["大白话描述"] --> SLOTS["slots/<br/>schema/extract/gap 🟨"]
    SLOTS --> GAPS["gap 缺口追问 🟨"]
    GAPS --> RENDER["render/render.py<br/>策略渲染 🟨"]
    RENDER --> BUILD["build.py<br/>唯一落盘点 🟨"]
    BUILD --> SWEEP["sweep_params*.py<br/>参数扫描 🟨"]
    SWEEP --> PKG["packages/<br/>策略包 🟩 产物"]
    BUILD --> VERIFY["verify/<br/>q12/q8_trace 🟨"]
    VERIFY -.->|"调用"| KH["kh.exe 🟥外部"]
    W4["w4/<br/>session/run_kh_c 🟨"] --> RENDER
    W4 --> SLOTS
    W4 --> VERIFY
    LLM["llm/ 🟨 未接线"] -.->|"待接线"| SLOTS
    METHODS["methods/<br/>方法论 yaml 🟩"] --> SLOTS
```

**读图说明**：`c/` 内部关系最密——`c/w4` 调 `c/slots`、`c/render`、`c/verify`；`llm/` 的提示词配置在此处体现，但**代码中没有 import 调用**（待接线）。`methods/*.yaml` 是方法论真源，不硬编码进代码（宪法第 5 条）。

**子模块表**：

| 子模块 | 职责 | 状态 |
|---|---|---|
| `slots/` | 槽位定义、抽取、缺口 | 🟨 |
| `render/` | 策略渲染 | 🟨 |
| `w4/` | W4 生产线会话 | 🟨 |
| `verify/` | 质量校验 | 🟨 |
| `methods/` | 方法论 yaml（真源） | 🟩 |
| `packages/` | 策略包产物 | 🟩 产物 |

**关键文件表（穷举正式 `.py`，排除 `packages/`、`out/`、`work/`、`_ledger/artifacts/`、`verify/r*_pkg*/` 下自动生成的 `strategy.py`）**：

| 文件 | 职责 |
|---|---|
| `c/__init__.py` | 包初始化 |
| `c/backfill_b_gates.py` | B 组闸门回填 |
| `c/build.py` | 唯一落盘点（14 项自检） |
| `c/expand_pool.py` | 候选池扩展 |
| `c/kh_plan.py` | kh 计划 |
| `c/make_golden_ext.py` | golden 扩展 |
| `c/methods_loader.py` | 方法论加载 |
| `c/migrate_pkg_rank.py` | 包排名迁移 |
| `c/param_ref.py` | 参数引用（COMMISSION_RATE 等） |
| `c/rebuild_packages.py` | 包重建 |
| `c/strategy_registry.py` | 策略登记 |
| `c/sweep_params.py` | 参数扫描主入口 |
| `c/sweep_params_r34b.py` / `_r35.py` / `_r36.py` / `_r37.py` | 各轮扫描 |
| `c/verify_pkg.py` | 包校验 |
| `c/verify_pkg_iface_r35.py` / `_r36.py` / `_r37.py` / `_r37a.py` / `_r37b.py` / `_r37c.py` | 接口校验各轮 |
| `c/render/__init__.py` / `c/render/render.py` | 渲染 |
| `c/slots/__init__.py` / `c/slots/extract.py` / `c/slots/gap.py` / `c/slots/schema.py` | 槽位 |
| `c/verify/__init__.py` / `c/verify/q12.py` / `c/verify/q8_trace.py` / `c/verify/run_kh.py` / `c/verify/verify_strategy_naming.py` | 校验 |
| `c/w4/__init__.py` / `c/w4/plain.py` / `c/w4/run_kh_c.py` / `c/w4/session.py` | W4 会话 |

> 排除：`c/w4/_backup/`（备份）、`c/w4/_ledger/artifacts/`（产物）、`c/out/`、`c/work/`、`c/packages/`、`c/verify/r*_pkg*/`（生成物）。

**出入口**：入 = 用户大白话 + `methods/*.yaml`；出 = `c/packages/` 策略包 → `ui/`。

**状态与证据**：🟨 开发中。证据 = `c.build` 14 项自检 + `from c.slots import schema`（8 处）/ `from c.render import render`（14 处）import 扫描 + 交付包手册"未实现三项"已有文件但需现状复核。

---

#### 3.5.4 `d/` 采集与风控 🟨

**职责**：30+ 外部数据源采集、因子计算、事件聚合、信号评分、仓位与指令表生成。是**子模块最多**的模块。

**内部功能图**：

```mermaid
flowchart LR
    subgraph SOURCES["sources/ · 30+ 数据源 🟨"]
        S1["s_tencent/s_sina/s_akshare..."]
        S2["s_tdx/s_mootdx/s_csindex..."]
    end
    SOURCES -->|"flow.py 限速采集"| COLLECT["collect/flow.py 🟨"]
    COLLECT --> RAW["data/*.parquet 原始 🟩"]
    RAW --> FACTOR["f/<br/>compute/anomaly/backfill 🟨"]
    FACTOR --> FOUT["d/out/f_daily.parquet 🟩 产物"]
    RAW --> EVENTS["events/<br/>ingest/resolve 🟨"]
    EVENTS --> EOUT["d/out/alerts_*.json 🟩 产物"]
    FOUT --> GATE["gate/<br/>score/exposure/broker 🟨"]
    EOUT --> GATE
    GATE --> ORDERS["gate/orders.py<br/>指令表 🟨"]
    ORDERS --> OUTFILE["d/out/orders_*.csv 🟨 产物"]
    SCHED["schedule.py + ingest/scheduler.py<br/>调度 🟨"] --> COLLECT
```

**读图说明**：`d/sources/` 有 30+ 个数据源适配器，全部是**外部依赖封装**——`s_tencent.py` 等文件名即数据源名。`gate/` 是风控核心，但当前 `orders_*.csv` 缺 `side` 等列，所以下游 `e/` 只能降级。

**子模块表**：

| 子模块 | 职责 | 状态 |
|---|---|---|
| `sources/` | 30+ 外部数据源适配器 | 🟨 |
| `collect/` | 采集与限速 | 🟨 |
| `f/` | 因子计算、异常、回填 | 🟨 |
| `events/` | 事件摄入与解析 | 🟨 |
| `gate/` | 评分/敞口/仓位/指令 | 🟨 |
| `ingest/` | 调度 | 🟨 |
| `cnindex_archive/` | 指数归档 | 🟨 |
| `verify/` | 校验 | 🟨 |

**关键文件表（穷举正式 `.py`，排除 `tests_r41/`、`testset_guard.py`、`sources/_probe.py`、`_bak`）**：

| 文件 | 职责 |
|---|---|
| `d/__init__.py` / `d/data_root.py` / `d/frontier.py` / `d/kh_paths.py` / `d/pipeline.py` / `d/schedule.py` / `d/trade_cal.py` / `d/factor_store.py` | 核心与工具 |
| `d/collect/__init__.py` / `d/collect/flow.py` | 采集 |
| `d/events/__init__.py` / `d/events/ingest.py` / `d/events/resolve.py` | 事件 |
| `d/f/__init__.py` / `d/f/anomaly.py` / `d/f/backfill_tdx.py` / `d/f/compute.py` | 因子 |
| `d/gate/__init__.py` / `d/gate/active_rebalance.py` / `d/gate/broker.py` / `d/gate/exposure.py` / `d/gate/limits.py` / `d/gate/orders.py` / `d/gate/plan_snapshot.py` / `d/gate/rebalance.py` / `d/gate/score.py` / `d/gate/vol_target.py` | 风控闸门 |
| `d/ingest/__init__.py` / `d/ingest/scheduler.py` | 调度 |
| `d/cnindex_archive/__init__.py` / `d/cnindex_archive/archive.py` | 指数归档 |
| `d/sources/__init__.py` / `d/sources/base.py` + `s_*.py`（30+ 个，见目录） | 数据源 |
| `d/verify/__init__.py` / `d/verify/cross.py` / `d/verify/streak.py` | 校验 |

**出入口**：入 = 30+ 外部数据源 + `data/*.parquet`；出 = `d/out/orders_*.csv`、`f_daily.parquet`、`alerts_*.json` → `e/` 与 `ui/`。

**状态与证据**：🟨 开发中。证据 = `from d.trade_cal import Calendar`、`from d.gate.score import MAX_SYMBOL_POS, T_LOW` 等 import 扫描 + `d/out/` 产物实存 + `orders_*.csv` 缺列见 `e/README.md`。

---

#### 3.5.5 `e/` 绩效复盘与干预 🟩

**职责**：把成交记录变成"策略还行不行"的判断，并**建议**回喂给 `d/`。不改策略逻辑、不下单。

**内部功能图**：

```mermaid
flowchart LR
    ORDERS["d/out/orders_*.csv<br/>（缺列降级）"] --> INGEST["ingest/<br/>csv/dedup/ocr/paper 🟩"]
    REVIEW["review.py<br/>五节复盘 🟩"] --> METRICS["metrics/<br/>perf/health/attribution 🟩"]
    INGEST --> STORE["store.py 🟩"]
    METRICS --> STORE
    STORE --> DB[("e/e.db<br/>8张表 🟩")]
    DB --> HEALTH["out/health_report.json 🟩"]
    METRICS --> INTER["intervene/<br/>queue/rules/apply 🟩"]
    INTER --> DB
    INTER --> SNAP["snapshots/*.json<br/>回滚快照 🟩"]
    RUN["run_daily.py<br/>主入口 🟩"] --> INGEST
    RUN --> REVIEW
    RUN --> METRICS
    RUN --> INTER
    SELF["selftest.py<br/>退出码0 🟩"] --> RUN
```

**读图说明**：`e/` 是**内部依赖最自洽**的模块——8 处 `from e.config import CFG`、多个 `from e.store import iso, sha`，形成闭环。硬规则（sim/live 不混算、OCR 永不驱动干预、无快照不许 apply）都落在代码里，见 `e/README.md`「硬规则落在哪」表。

**子模块表**：

| 子模块 | 职责 | 状态 |
|---|---|---|
| `ingest/` | 成交摄入（csv/dedup/ocr/paper） | 🟩 |
| `metrics/` | 绩效、健康度、归因 | 🟩 |
| `intervene/` | 干预队列、规则、执行 | 🟩 |
| `store.py` + `e.db` | 账本（8 表） | 🟩 |
| `snapshots/` | 配置快照回滚 | 🟩 |

**e.db 表结构（精确表名）**：`trades`、`interventions`、`cooldowns`、`strategy_state`、`snapshot_index`、`audit_log`、`e_state`、`order_trace`。关键字段：`account`（sim/live 隔离）、`source_channel`（必须一路带到指令表）、`side_inferred`（缺列推断标记）。

**关键文件表（穷举正式 `.py`）**：

| 文件 | 职责 |
|---|---|
| `e/__init__.py` / `e/config.py` / `e/ledger.py` / `e/order_contract.py` / `e/review.py` / `e/run_daily.py` / `e/store.py` | 核心 |
| `e/ingest/__init__.py` / `e/ingest/account_state.py` / `e/ingest/csv_parser.py` / `e/ingest/dedup.py` / `e/ingest/ocr.py` / `e/ingest/paper.py` | 摄入 |
| `e/intervene/__init__.py` / `e/intervene/apply.py` / `e/intervene/queue.py` / `e/intervene/rules.py` | 干预 |
| `e/metrics/__init__.py` / `e/metrics/attribution.py` / `e/metrics/health.py` / `e/metrics/perf.py` | 指标 |

**出入口**：入 = `d/out/orders_*.csv`（缺列）；出 = `e/out/*.json` → `ui/`，`interventions` → `d/`（待验收）。

**状态与证据**：🟩 已完成（有已知缺口）。证据 = `python -m e.selftest` 退出码 0 + `CREATE TABLE` 8 张表实存 + `e/README.md` 硬规则表。

---

#### 3.5.6 `engine/` 回测与闸门引擎 🟩

**职责**：提供通用回测、DSL 解析、闸门校验、假设生成等引擎能力，被 `b/c` 复用。

**内部功能图**：

```mermaid
flowchart LR
    DSL["dsl.py<br/>表达式解析 🟩"] --> OPS["ops.py<br/>算子实现 🟩"]
    OPS --> EVAL["evaluate.py<br/>求值 🟩"]
    EVAL --> BACKTEST["backtest.py<br/>回测 🟩"]
    HYPO["hypotheses.py / hypotheses_r6.py<br/>假设生成 🟩"] --> MUTATE["mutate.py<br/>变异 🟩"]
    MUTATE --> POOL["pool.py<br/>候选池 🟩"]
    POOL --> DEDUPE["dedupe.py<br/>去重 🟩"]
    GATES["gates.py<br/>统计闸门 🟩"] --> RUNNER["runner.py<br/>统一执行 🟩"]
    BACKTEST --> RUNNER
    DEDUPE --> RUNNER
    PANEL["panel.py<br/>面板数据 🟩"] --> EVAL
    LEDGER["ledger.py<br/>账本 🟩"] --> RUNNER
    RUNNER -.->|"未打通"| D_GATE["d/gate 🟨"]
```

**读图说明**：`engine/` 是**纯引擎层**，不依赖业务模块，因此状态最干净（🟩）。它到 `d/gate` 的虚线是"引擎算出的信号如何进入风控"这条链尚未联调。

**关键文件表（穷举正式 `.py`）**：`engine/__init__.py`、`engine/backtest.py`、`engine/dedupe.py`、`engine/dsl.py`、`engine/evaluate.py`、`engine/gates.py`、`engine/hypotheses.py`、`engine/hypotheses_r6.py`、`engine/ledger.py`、`engine/mutate.py`、`engine/ops.py`、`engine/panel.py`、`engine/pool.py`、`engine/runner.py`。

**出入口**：入 = `b/c` 的策略表达式 + `data/*.parquet`；出 = 闸门结论 → 原路返回 `b/c`（→ `d/gate` 未打通）。

**状态与证据**：🟩 已完成。证据 = `engine/_selftest.py`、`gates_selftest.py` 齐全 + `from engine.runner import Runner`、`from engine.panel import load_panel`、`from engine.ledger import Ledger` import 扫描。

---

#### 3.5.7 `llm/` LLM 通道 🟨（未接线）

**职责**：封装 LLM 调用与提示词版本。当前状态是**通道已建好、但没有任何业务模块在代码层调用它**——全仓仅 `llm/__init__.py` 一处 import。这是"模块存在 ≠ 已接线"的典型实例。

**内部功能图**：

```mermaid
flowchart LR
    CONFIG["config.yaml<br/>model/base_url/api_key_env 🟨"] --> CLIENT["client.py<br/>统一客户端 🟨"]
    PROMPTS["prompts/<br/>brief.md 🟨"] --> CLIENT
    CLIENT -.->|"无代码调用方（待接线）"| B["b/batch.py 🟨"]
    CLIENT -.->|"无代码调用方（待接线）"| W4["c/w4/session.py 🟨"]
    CLIENT -.-> API["外部 LLM API 🟥外部"]
```

**读图说明**：`llm/` 只有 1 个 `.py` 文件 + 1 个提示词文件，是**最小的模块**，因为它**尚未被任何业务代码调用**，所以首要任务不是"解耦"而是"先接线 + 建立稳定契约"（第 10 节）。

**关键文件表（穷举正式 `.py`）**：`llm/__init__.py`、`llm/client.py`。配置：`llm/config.yaml`、提示词：`llm/prompts/brief.md`、`hypothesize`（配置段）、`tdx2dsl`（配置段）。

**出入口**：入 = 尚无人调用（待接线）；出 = LLM 响应（设计上供 `b/c`，当前未接通）。

**状态与证据**：🟨 开发中。证据 = `llm/config.yaml` 集中配置 + `brief-v1/hypo-v1/tdx-v1` 硬编码版本 + 全仓 import 扫描仅 `llm/__init__.py` 一处（即无业务调用方）。

---

#### 3.5.8 `ui/` 看板与接口 🟩

**职责**：本地看板服务、7 个页面、40+ 个 API 端点、参数台、主题切换。

**内部功能图**：

```mermaid
flowchart LR
    SERVER["server.py<br/>Flask 服务 8877 🟩"] --> API["api/*<br/>40+ 适配器 🟩"]
    API --> ADAPT["adapt_a/b/c<br/>业务适配 🟩"]
    API --> PARAM["param_api/param_basis<br/>参数台 🟩"]
    API --> OVER["overview_today/brief<br/>首屏 🟩"]
    API --> MISC["jobs/probe_api/stubs<br/>任务与探针 🟩"]
    ADAPT --> DATA["data/*.parquet 🟩"]
    ADAPT --> B["b/packages 🟩"]
    ADAPT --> C["c/packages 🟩"]
    ADAPT --> E["e/out 🟩"]
    PRESENTER["presenter.py<br/>展示层 🟩"] --> SERVER
    STATIC["static/<br/>页面与CSS 🟩"] --> SERVER
    LAUNCH["start_board.bat / open_board.vbs<br/>启动器 🟩"] --> SERVER
    SERVER -.->|"iframe 嵌入"| DSH["DSH 壳 🟥外部"]
```

**读图说明**：`ui/api/` 下有 40+ 个适配器文件，每个对应一组端点（见第 7 节接口清单）。`server.py` 默认端口 8877（8787 是别的项目）。

**关键文件表（穷举正式 `.py`，排除 `_设计交接包/`、`_check_tokens.py`）**：`ui/server.py`、`ui/presenter.py`；`ui/api/` 下 40+ 个适配器：`__init__.py`、`adapt_a.py`、`adapt_actions.py`、`adapt_b.py`、`adapt_c.py`、`adapt_meta.py`、`adapt_overview.py`、`adapt_runs.py`、`admin.py`、`ask.py`、`config_bridge.py`、`exposure_api.py`、`factor_api.py`、`freshness.py`、`jobs.py`、`live_adapters.py`、`loop_quality.py`、`methods_api.py`、`mining_api.py`、`overview_brief.py`、`overview_sources.py`、`overview_today.py`、`param_api.py`、`param_basis.py`、`param_docs.py`、`param_graph.py`、`param_report.py`、`param_six.py`、`param_write.py`、`parquet_meta.py`、`pref.py`、`probe_api.py`、`provenance.py`、`strategy_verdict.py`、`stubs.py`、`trace_api.py`、`tunable_params.py`。

**出入口**：入 = `data/b/c/e` 的产物；出 = HTTP 响应 → 浏览器/DSH 壳 → `accept/` 探针。

**状态与证据**：🟩 已完成。证据 = `start_board.bat` 幂等验证 + `/api/overview` = 200 + `/api/meta/health` = 200 + 第 5 节验证点。

---

#### 3.5.9 `accept/` 验收与探针 🟩

**职责**：验收闸门、报告渲染、38 条探针的落地与账本校验。

**内部功能图**：

```mermaid
flowchart LR
    CHECK["check.py<br/>闸门检查 🟩"] --> REPORT["report.py<br/>报告 🟩"]
    RECHECK["lastcheck.py / rerun.py<br/>复核与重跑 🟩"] --> CHECK
    GATE["_loop_gate.py<br/>轮次闸门 🟩"] --> CHECK
    BASE["_baseline_assert.py<br/>基线断言 🟩"] --> CHECK
    PROBE["scripts/probes/p01-p38<br/>38 条探针 🟩"] --> RESULT["state/loop/result_*.json 🟩"]
    RESULT --> GATE
    BOARD["board_negcontrol.py<br/>看板反例 🟩"] --> PROBE
    SAFEOUT["_safeout.py<br/>安全输出 🟩"] --> REPORT
    REPORT --> HTML["reports/*.html 🟩 产物"]
```

**读图说明**：`accept/` 与 `scripts/probes/` 是**验收层的一体两面**——`accept/` 是闸门与报告，`probes/` 是 38 条可复现探针。状态判据"命令+产物+文档"在这里体现得最完整。

**关键文件表（穷举正式 `.py`，排除 `_drills/`、`_test_manifest_check.py`）**：`accept/_baseline_assert.py`、`accept/_loop_gate.py`、`accept/_safeout.py`、`accept/board_negcontrol.py`、`accept/check.py`、`accept/gate_breakdown.py`、`accept/lastcheck.py`、`accept/render_last_report.py`、`accept/report.py`、`accept/rerun.py`、`accept/run_m6_accept.py`。

**出入口**：入 = 各模块产物 + `state/loop/` 账本；出 = `reports/*.html` + 探针结论 → 账本。

**状态与证据**：🟩 已完成。证据 = 本快照实测 `run_probes.py` 38/38 GREEN 退出码 0 + `preflight.py` 退出码 0。

---

#### 3.5.10 `scripts/` 脚本层 🟩

**职责**：自检、探针、数据构建、账本维护、同步、修复等**重复工作的固化**（宪法第 15 条）。

**内部功能图**：

```mermaid
flowchart LR
    subgraph SCRIPT_GROUP["scripts/ 脚本分类（共 300+ 个）"]
        PROBES["probes/<br/>38 条探针 🟩"]
        PRE["preflight.py / run_probes.py<br/>开机自检 🟩"]
        SYNC["sync_backlog.py<br/>两账同步 🟩"]
        BUILD["p1_*/build_*<br/>数据构建 🟩"]
        VERIFY["verify_*/check_*<br/>专项验证 🟩"]
        FIX["_r59_*/fix_*<br/>轮次修复 🟩"]
        AUDIT["audit/*<br/>审计 🟩"]
    end
    PROBES --> RESULT["state/loop/result_*.json 🟩"]
    PRE --> PROBES
    BUILD --> DATA["data/*.parquet 🟩"]
    VERIFY --> RESULT
    SYNC --> BACKLOG["backlog/tasks 🟩"]
    FIX --> STATE["state/loop/*.json 🟩"]
```

**读图说明**：`scripts/` 文件极多（300+），**不逐个列文件**（会淹没文档），按用途分 7 类。其中 `probes/p01–p38` 是核心，`preflight.py`/`run_probes.py` 是客户可跑的入口。

**关键文件表（分类，不穷举 300+）**：

| 类别 | 代表文件 | 用途 |
|---|---|---|
| 开机自检 | `preflight.py`、`run_probes.py`、`tu_preflight.py` | 客户可跑入口 |
| 38 条探针 | `probes/p01_*.py` … `p38_*.py`、`probes/_common.py` | 可复现验收 |
| 两账同步 | `sync_backlog.py`、`enrich_backlog_cards.py` | backlog ↔ state/loop |
| 数据构建 | `p1_1_meta.py` ~ `p1_5_t6_split.py`、`make_bars_train.py` | parquet 生成 |
| 专项验证 | `verify_*.py`、`check_*.py`（各 40+） | 单项断言 |
| 轮次修复 | `_r59_*.py`、`fix_*.py`、`rebuild_*.py` | 账本维护 |
| 审计 | `audit/*.py` | 专项审计 |

**出入口**：入 = 各模块产物；出 = 账本、报告、parquet。

**状态与证据**：🟩 已完成。证据 = `preflight.py`/`run_probes.py` 实测退出码 0 + `sync_backlog.py --check` 退出码 0。

---

#### 3.5.11 `state/loop/` 状态账本 🟩（内部件）

**职责**：机器真源——轮次状态、裁定、参数、探针结果。**具体内容不对外披露**，本快照只画结构。

**内部功能图**：

```mermaid
flowchart LR
    LOOP["loop_state.json<br/>轮次状态 🟩"] --> GATE["闸门判定 🟩"]
    RULING["human_rulings.json<br/>裁定 🟩"] --> GATE
    RESULT["result_*.json<br/>探针结果 🟩"] --> GATE
    PARAMS["params.yaml<br/>参数真源 🟩"] --> GATE
    GATE --> BACKLOG["backlog/tasks<br/>协作视图 🟩"]
    GATE --> REPORT["reports/*.html 🟩"]
```

**读图说明**：`state/loop/` 是**机器裁判**，backlog 是**人机协作视图**，两者由 `sync_backlog.py` 对齐。**账本自洽 ≠ 产品可用**（宪法第 6 条）——这是半成品阶段最需要客户理解的一点。

**关键文件表**：仅列结构类型，不列具体账本内容：`loop_state.json`、`human_rulings.json`、`result_*.json`、`params.yaml`、`baseline.json`、`issues_*.json`（均以实际文件为准）。

**出入口**：入 = `scripts/` 写入；出 = `accept/`、`ui/` 读取。

**状态与证据**：🟩 已完成（内部件）。证据 = `sync_backlog.py --check` 退出码 0。

---

### 3.6 状态与证据汇总表

> 判据：命令 + 产物 + 文档，三者齐全 = 🟩。

| 模块 | 状态 | ① 可跑命令 | ② 落盘产物 | ③ 文档声明 |
|---|---|---|---|---|
| `data/` | 🟩 | `scripts/p1_3_verify.py` | 4 个 parquet | 交付包手册第四节 |
| `b/` | 🟨 | `b._regress_w3`、`b.batch` | `b/packages/` | `b/README.md` 待裁项 |
| `c/` | 🟨 | `c.build`（14 项自检） | `c/packages/` | 交付包手册第三之二节 |
| `d/` | 🟨 | `d/events/selftest.py` | `d/out/orders_*.csv` | `交付包/00-先看这个.md` |
| `e/` | 🟩 | `python -m e.selftest` | `e/e.db` 8 表、`e/out/` | `e/README.md` |
| `engine/` | 🟩 | `engine/_selftest.py` | 闸门结论 | 模块内自检 |
| `llm/` | 🟨 | 无独立自检 | `config.yaml` | 第 10 节重构计划；import 扫描仅自身 |
| `ui/` | 🟩 | `start_board.bat` | `logs/ui-*.log` | `看板启动说明.md` |
| `accept/` | 🟩 | `run_probes.py` | `reports/*.html` | 本快照实测 |
| `scripts/` | 🟩 | `preflight.py` | 账本 JSON | `AGENTS.md` 第三节 |
| `state/loop/` | 🟩 | `sync_backlog.py --check` | 账本 JSON | `CONSTITUTION.md` §5 |

**未达标（🟨/🟥）的原因**：`b/c/d` 缺"完整闭环产物"或存在已知缺口（对拍窗口越界、订单缺列）；`llm/` 缺独立自检、无业务调用方（待接线）；`engine → d`、`e → d` 两条链路未联调。

---

### 3.7 技术备注：临时写法 / 硬编码 / 临时提示词（后续要清理）

| # | 临时点 | 位置 / 表现 | 后续处理 |
|---|---|---|---|
| T1 | 依赖未声明 | 无 `pyproject.toml` / `requirements.txt`，环境靠 `.venv` 现状 | 迁移到 `uv` + 锁定文件（第 10 节） |
| T2 | 脚本路径不一致 | 文档中写 `scripts/xxx.py`，真实在 `quant/scripts/xxx.py` | 路径归一（第 10 节） |
| T3 | 临时 CSS 兜底 | `ui/static/ui_common.css` 末尾一条隐藏规则，规避外部壳注入的假标题栏 | 外部壳修好后整段删除 |
| T4 | 硬编码的提示词版本 | `llm/config.yaml` 中 `brief-v1` / `hypo-v1` / `tdx-v1` 等版本号 | 随 AI 层接线与解耦一并治理 |
| T5 | 单一模型选型 | 当前固定单一模型与接口地址，属于临时选型 | 解耦后支持切换 |
| T6 | 哨兵告警只喊不改 | 行情基准窗口越界时仅打印告警，不自动改数据 | 需人工裁定后修（第 9 节） |
| T7 | 参数扫描脚本按轮次散落 | `c/sweep_params_r34b/r35/r36/r37.py` 各一份 | 统一为配置驱动 |
| T8 | 数据源适配器逐个手写 | `d/sources/s_*.py` 30+ 个 | 后续抽象统一接口 |

---

### 3.8 故意绕过的坑（客户测试时请勿当成 bug）

| 现象 | 真实原因 | 是否缺陷 |
|---|---|---|
| 看板嵌在外部壳里时顶部 36px 被盖 | 外部壳把自绘标题栏脚本注入进了所有子 frame；本项目已加 CSS 兜底，根因在外部壳 | 外部依赖问题，已有临时规避 |
| 环境 TEMP 未指向指定临时目录 | 只影响大文件临时写，不阻塞开跑 | 环境配置，不是功能缺陷 |
| 复盘第 2 节降级为摘要 | 订单文件缺 `side` 等列，代码按推断处理并标记 `side_inferred` | 数据缺口，已有明确标记 |
| OCR 只吃旁路文本 | 本机未安装 OCR 引擎，代码明确报错不静默丢数据 | 环境限制，不是 bug |
| 每周强制对账默认关闭 | 当前 CSV 通道只有零星数据，打开会误报不通过 | 刻意默认关闭，待数据稳定后开启 |
| `d/out/orders_*.csv` 只有 2023-12-29 一份 | 真实订单产物稀缺，E 按 `buy` 推断并标记 | 数据缺口，不是代码 bug |
| 38 探针全绿但业务未闭环 | 探针覆盖账本一致性与关键链路，不等于业务验收 | 半成品阶段正常现象 |

---

### 3.9 本节证据来源索引

| 编号 | 证据 | 来源 |
|---|---|---|
| E1 | 行数基准、W0-W8 职责、已有实现/未实现三项、5 个卡点 | `交付包/00-先看这个.md` |
| E2 | 22 条项目宪法（配置报错、断言硬失败、账本自洽≠产品可用等） | `CONSTITUTION.md` |
| E3 | b/ 待裁项（对拍窗口越界、STD ddof 未实测） | `quant/b/README.md` |
| E4 | e/ 硬规则表、已知缺口、8 张表 | `quant/e/README.md` + `e/*.py` 的 `CREATE TABLE` |
| E5 | 跨模块 import 关系（8 处 `from e.config`、14 处 `from c.render` 等） | 全模块 `.py` 的 import 扫描 |
| E6 | 看板启动、端口 8877、幂等验证、dsh 插件 404 | `quant/看板启动说明.md` |
| E7 | DSH 壳标题栏注入根因与 CSS 兜底 | `docs/BUG-dsh-shell-chrome-injected-into-iframes.md` |
| E8 | 实测 preflight 退出码 0、probes 38/38 GREEN 退出码 0 | 本快照生成时实跑 |
| E9 | 全部 .py 文件清单与子目录结构 | 文件系统扫描（排除 `_bak`/`test`/`selftest`/产物） |
| E10 | 40+ API 端点 | `quant/ui/server.py` 路由声明 |

---

## 4. 环境、依赖与运行限制

### 4.1 支持环境（只写实际测过的）

| 项 | 实测值 |
|---|---|
| 操作系统 | Windows |
| Python | 3.12.10 |
| 虚拟环境 | 项目内 `.venv`（不使用全局 Python） |
| 看板访问 | 本地浏览器 / 独立应用窗口 |

> 未在 Linux / macOS / 容器环境验证，不宣称支持。

### 4.2 依赖清单

- 当前项目**没有统一、规范的依赖声明文件，也没有锁定依赖版本**。
- 这意味着：**不能保证在另一台机器上复现完全一致的环境**。
- 具体第三方包清单：**【待确认】**——交付前需补充一份经核实的依赖清单。
- 正在进行的改造：后续将引入 `uv` + `pyproject.toml` + `uv.lock` 统一锁定环境（详见第 10 节）。

### 4.3 运行限制（重要）

- **仅支持本地测试，不建议上生产。**
- 当前版本**禁止投入正式业务或实盘使用**。
- 密钥、配置**仅供内部测试，禁止对外公开**；模型密钥写在项目根 `.env`，不写进代码或配置模板。
- 模型、数据通道等为**临时选型，后续可能更换**。

### 4.4 密钥与配置

- LLM 通道配置集中在 `quant/llm/config.yaml`，密钥通过环境变量注入（如 `DEEPSEEK_API_KEY`）。
- 当前配置值属于内部测试参数，后续会调整，不建议据此建立外部依赖。

---

## 5. 部署 & 启动步骤（只写当前能跑通的流程）

> 说明：本节只覆盖**看板启动 + 自检命令**。其他模块的完整投喂流程尚未纳入本快照。

### 5.1 启动看板（当前可跑通）

在**项目根**执行（路径均相对项目根）：

```bat
quant\start_board.bat
```

- 脚本会探测本地 8877 端口：已在监听则直接退出（幂等）；否则用 `.venv` 的 Python 起服务。
- 日志写入 `quant\logs\ui-YYYYMMDD.log`。
- 打开窗口：运行 `quant\open_board.vbs`，成功则打开本地看板窗口；失败会弹出提示页。

### 5.2 自检命令（当前可跑通）

```bash
# 开机自检：期望退出码 0
quant/.venv/Scripts/python.exe quant/scripts/preflight.py

# 自动化探针：期望 RED/BROKEN 0、38 条全 GREEN、退出码 0
quant/.venv/Scripts/python.exe quant/scripts/run_probes.py
```

> ⚠ 注意路径：是 `quant/scripts/`，**不是** `scripts/`。写错会报 `FileNotFoundError`。

### 5.3 配置说明（临时测试参数，后续会调整）

- 看板端口默认 **8877**（8787 属于另一个项目，不要混用）。
- LLM 模型、接口地址、提示词版本均为当前测试值，后续会调整或替换。

### 5.4 启动后验证点（3 条核心验证）

1. `preflight.py` 退出码为 0，结论为"可以开跑"。
2. `run_probes.py` 输出 `合计 38 条：RED/BROKEN 0 / BLOCKED 0 / GREEN 38`，退出码 0。
3. 本地看板页面能打开，首屏有数据（非空白、非报错页）。

### 5.5 已知启动失败场景（提前写好，减少来回沟通）

| 现象 | 原因 | 处理 |
|---|---|---|
| `can't open file 'scripts/preflight.py'` | 脚本路径写错，真实路径在 `quant/scripts/` | 改用完整相对路径 |
| preflight 出现 1 条 WARN | TEMP/TMP/TMPDIR 未指向指定临时目录 | 不影响开跑；如要消除，设置三条环境变量 |
| 看板插件面板 404 | 外部壳当前进程未加载插件 | 重启外部壳后生效；独立窗口不受影响 |
| 端口连不上 | 8787 是别的项目端口，本项目是 8877 | 核对端口；查日志 `quant\logs\` |
| 看板顶部被盖 36px | 外部壳注入问题，非本项目页面溢出 | 已有 CSS 兜底；根因需外部壳修复 |

---

## 6. 现有功能使用说明

> 只写已经能操作的功能。未完成功能不写操作步骤。

### 6.1 看板浏览

- 启动看板后，可直接查看首屏总览、参数、事件分析、今日建议等页面。
- 首屏数据取自本地数据文件；如某块显示"不可用"，说明对应数据源缺失，**不是 bug**。

### 6.2 绩效复盘（示例命令）

在 `quant/` 目录下执行：

```powershell
# 每日主流程（自动发现订单文件；没有则用夹具自测）
python -m e.run_daily --date 2026-11-16 --account sim

# 明确用夹具
python -m e.run_daily --date 2026-11-16 --account sim --source fixtures

# 自检（退出码 0 才算过）
python -m e.selftest
```

### 6.3 公式转译与构建（示例命令）

```powershell
# 公式转译批量链自检
python -m b._regress_w3

# 策略构建
python -m c.build
```

### 6.4 快速验证用例（给客户跑的 3 条）

| # | 命令 | 期望 |
|---|---|---|
| 1 | `preflight.py` | 退出码 0 |
| 2 | `run_probes.py` | 38/38 GREEN，退出码 0 |
| 3 | 打开本地看板首屏 | 有数据、无报错页 |

---

## 7. 接口说明

### 7.1 已开放接口（看板服务，本地 8877）

> ⚠ 入参出参**随时可能改动**，不建议基于当前接口做二次集成。
> ⚠ 接口**未稳定，后续会发生破坏性变更**；本快照不提供兼容承诺。

| 分组 | 端点 |
|---|---|
| 元信息 | `/api/meta/health`、`/api/meta/enums`、`/api/meta/not_wired`、`/api/provenance` |
| 首屏 | `/api/overview`、`/api/overview/analysis`、`/api/overview/analysis/request`、`/api/ask` |
| 偏好/主题 | `/api/pref`、`/api/theme/list` |
| A 模块 | `/api/a/tasks`、`/api/a/form`、`/api/a/task`、`/api/a/run`、`/api/a/round`、`/api/a/stop`、`/api/a/finalize` |
| B 模块 | `/api/b/parse`、`/api/b/translate`、`/api/b/verify`、`/api/b/report`、`/api/b/grid`、`/api/b/package` |
| C 模块 | `/api/c/types`、`/api/c/template`、`/api/c/answer`、`/api/c/preview`、`/api/c/finalize`、`/api/c/mode`、`/api/c/draft` |
| D 模块 | `/api/d/config`、`/api/d/preview`、`/api/d/orders`、`/api/d/conflicts`、`/api/d/liquidate` |
| E 模块 | `/api/e/import`、`/api/e/report`、`/api/e/interventions`、`/api/e/approve` |
| 其他 | `/api/job` |

### 7.2 待开发接口

- 接口定版后会补充正式契约文档与版本策略。
- 当前不承诺新增接口的时间表。

---

## 8. 数据说明

### 8.1 当前数据构成（按项目实际，非知识库/向量库）

| 数据 | 载体 | 说明 |
|---|---|---|
| ETF 清单 / 日线 | `data/*.parquet` | 训练段与测试段分开存放 |
| 账本 / 成交 | `quant/e/e.db`（sqlite） | sim 与 live 严格隔离 |
| 机器状态账本 | `state/loop/` | 内部件，内容不对外披露 |
| 复盘产物 | `e/out/*.json` | 健康报告、干预清单等 |

### 8.2 导入方式

- 当前导入方式为**项目内脚本处理**，属于过渡方案，后续会调整。
- 不承诺当前导入路径长期不变。

### 8.3 数据结构与变更

- 数据结构**可能调整**；调整后旧产物可能需要重新生成。
- 数据是否会在后续迭代中清空重生成：**【待确认】**——本快照不臆断，交付前需明确。

### 8.4 数据留存与安全现状

- **如实说明**：当前版本没有完善的数据隔离与脱敏机制。
- 仅在本地测试环境使用，不要放入敏感或真实客户数据。

---

## 9. 日志、报错 & 已知问题

### 9.1 已知问题清单（逐条，按两类分）

**A 类：计划修复**

| # | 问题 | 影响 | 计划 |
|---|---|---|---|
| K1 | 文档中的脚本路径写 `scripts/`，真实在 `quant/scripts/` | 按文档执行会报文件不存在 | 路径归一，纳入重构 |
| K2 | `d/out/orders_*.csv` 缺 `side` 等关键列 | 复盘第 2 节降级为摘要，按 `buy` 推断并标记 | 产物补列后自动恢复 |
| K3 | 行情基准窗口整段落在测试集内 | 对拍一致率的证据性受限 | 需人工裁定基准口径后修 |
| K4 | 依赖未声明、未锁定 | 无法保证跨机器复现 | 迁移到 `uv` + 锁定文件 |
| K5 | LLM 通道与业务耦合 | 换模型/换逻辑改动面大 | AI 层解耦 |

**B 类：短期接受，后期统一处理**

| # | 问题 | 影响 | 处理方式 |
|---|---|---|---|
| K6 | 外部壳把假标题栏注入 iframe | 看板嵌在壳里时顶部 36px 被盖 | CSS 兜底，已规避；根因在外部壳 |
| K7 | 本机无 OCR 引擎 | 截图通道只能吃旁路文本 | 明确报错，不静默丢数据 |
| K8 | 每周强制对账默认关闭 | 不会误报对账失败 | 数据稳定后再开启 |
| K9 | `STD` 函数的 `ddof` 口径未与外部软件实测对照 | 极端情况下买卖点可能差异 | 需人工对照实测后定性 |
| K10 | 环境 TEMP 未指向指定目录 | 只影响大文件临时写 | 不阻塞开跑，配置问题 |

### 9.2 常见报错排查

| 报错 | 先看哪里 |
|---|---|
| 找不到脚本 | 核对路径是否在 `quant/scripts/` |
| 端口连不上 | 核对 8877；查 `quant\logs\` |
| 自检有 WARN | 看是哪一条；TEMP 那条不阻塞 |
| 页面顶部被盖 | 第 3.5 节"故意绕过的坑" |
| 复盘降级摘要 | 检查订单文件是否缺列 |

### 9.3 是 bug，还是"功能本来就没做"

| 现象 | 定性 |
|---|---|
| 按文档路径跑脚本报文件不存在 | 文档 bug（K1），会修 |
| 实盘通道未配置直接报错 | **不是 bug**，设计如此（禁止静默降级） |
| 接口调用返回结构变化 | **不是 bug**，接口未定版（第 7 节） |
| 某块数据显"不可用" | **不是 bug**，数据源缺失时如实标注 |
| 复盘第 2 节是摘要 | 数据缺口（K2），不是崩溃 |

---

## 10. 开发计划、里程碑 & 重构计划

> 只写目标，不写具体日期；正式交付时间待范围冻结后书面确认。

### 10.1 下一阶段里程碑（目标）

1. **完成依赖标准化**：引入 `uv` + `pyproject.toml` + `uv.lock`，实现跨机器环境一致。
2. **完成 AI 层接线与解耦**：`llm/` 先接入业务调用，再抽成独立组件，与 `b/`、`c/` 业务分离。
3. **完成路径 / 脚本归一**：文档路径与实际路径一致。
4. **接口稳定化**：定版接口契约与版本策略。

### 10.2 计划重构节点

| 重构项 | 范围 | 影响 |
|---|---|---|
| 依赖标准化 | 全项目依赖声明与锁定 | 需在干净环境重建 `.venv`，短期可能不兼容旧环境 |
| AI 层解耦 | `llm/` 与业务模块 | 提示词版本与调用方式会变，需回归测试 |
| 路径归一 | 文档、脚本、启动器 | 旧文档中的路径失效 |
| 接口稳定化 | 看板接口 | 定版前可能有破坏性变更 |

### 10.3 风险点（从实际技术难点提炼）

- **依赖迁移风险**：历史环境靠 `.venv` 现状维持，逐个梳理依赖工作量不小；迁移期间可能出现"本机能跑、客户机跑不起来"。
- **接口定版风险**：模块尚未全部联调，过早定版会导致后续返工。
- **账本一致性风险**：账本与真源需持续对齐，改动判据必须留痕复核。
- **外部壳依赖风险**：看板在外部壳内的显示问题根因不在本项目，修复节奏受外部影响。

### 10.4 验收计划

- 先行发布**测试版快照**供内部协作方试用与反馈。
- 待范围冻结、依赖标准化、接口定版完成后，进入**正式验收**。
- 正式验收标准与时间表另行书面确认。

---

## 11. 测试情况说明

### 11.1 当前完成的测试（实测结果）

| 测试 | 结果 | 环境 |
|---|---|---|
| 开机自检 `preflight.py` | 退出码 0，全绿（1 条环境 WARN） | Windows / Python 3.12.10 |
| 自动化探针 `run_probes.py` | 38 条全 GREEN，RED/BROKEN 0，退出码 0 | 同上 |
| 绩效模块自检 `python -m e.selftest` | 可用，退出码 0 才算过 | 同上 |
| 看板启动 | 独立窗口可访问，幂等已验证 | 同上 |

> 说明：自检覆盖的是**账本一致性、关键链路与模块自检**，不等于完整业务验收。

### 11.2 缺少的测试

- 无压力 / 并发测试。
- 无异常场景 / 边界输入测试。
- 无多租户 / 数据隔离测试。
- 无跨机器 / 多环境复现测试（依赖未锁定）。

### 11.3 不保证

- **不保证**生产稳定性、安全性、并发能力。
- **不保证**跨机器环境一致性。
- **不保证**接口兼容性与数据格式长期不变。

---

## 12. 版权、临时免责

- 本预览版本**仅限评估、演示、内部验证使用，不得投入正式业务或实盘使用**。
- 项目中的量化信号、健康度评分、策略建议等**仅供研究，不构成任何投资建议**；据此操作风险自负。
- 依赖的第三方组件与模型按其各自许可使用；具体声明在正式交付版中补齐。
- 配置与密钥属于内部测试资产，**禁止对外公开**。

---

## 13. 变更记录（快照记录）

| 版本 | 日期 | 变更内容 |
|---|---|---|
| v0.1 | 2026-12-06 | **首次半成品快照**：整理项目现状、已实现能力、风险与已知问题、运行方式、后续计划；明确"进度快照 + 风险透明"定位，避免被误读为完工交付。 |
| v0.2 | 2026-12-06 | **架构详解补强**：第 3 节重写为完整架构章节——新增分层架构总览图（含 W0-W8 映射）、数据流图、调用依赖图、风控→复盘时序图；为 11 个模块逐个绘制内部功能图，穷举正式 .py 关键文件表（排除备份/测试/生成产物），标注绿黄红状态、证据来源索引与读图说明。 |

> 每次向客户发送半成品时，在此表追加一条快照记录，版本号递增，写清新增、修复与架构调整。
