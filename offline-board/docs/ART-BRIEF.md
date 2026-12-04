# 纳佳工作台 · 离线全站视觉改造手册（给美术 / 视觉 Agent）

> 配套：`offline-board/README.md`（怎么打开、怎么更新数据）
> 参照图：`docs/screenshot-ink.png`（当前 ink 主题整页）
> **迁移用单文件**：`纳佳看板-单文件版.html` 是打包产物，不是编辑源 —— 改样式请改本手册 §2 里的 `assets/*.css` / 各页 HTML，再跑 `tools/bundle.py` 重新生成；直接改单文件会在下次打包时丢失。
> 看代码前先读第 0 节的三条铁律 —— 违反它们不是"风格问题"，是"页面不显示数据"。

---

## 0. 三条铁律

1. **JS 写入的 `id` 和 `aria-*` 不能动。** 页面里几乎所有数字都是脚本 `document.getElementById('ov-xxx').textContent = 值` 填进去的。改 id = 那一块永远空着，且控制台不一定报错。完整禁区清单见 §7。
2. **不许硬编码色值，只许用 CSS 变量。** 这是项目宪法级规则（`ui_common.css` 头注第 1 条）。硬编码一个 `#333` 的直接后果：换到 paper 浅色主题时它变成一块看不懂的黑斑。
3. **红涨绿跌，反过来就是错。** `.num-up` 是红、`.num-down` 是绿（A 股习惯）。不要按欧美惯例"修正"。

---

## 1. 这一站在回答什么

首页（总览）一句话：**「今天要不要动手，以及为什么」。**
其余九屏各回答一个具体问题，见 §2.5。十屏共用同一套导航、设计令牌与组件库。

它不是行情终端，也不是仪表盘大屏。读者只有一个场景：早上打开，30 秒内判断今天该不该交易、有没有东西坏了。所以视觉上真正要抢眼的是**结论**和**异常**，不是数据密度。

信息优先级（改造时按这个排层级）：

| 层级 | 内容 | 应得的视觉权重 |
|---|---|---|
| P0 | 页眉一句话结论 `#ov-headline` | 全屏最重，字号/对比度最高 |
| P1 | 探针红灯 `#nf65-f-red-banner`、质量闸门 `#ov-quality` | 出问题时必须压过一切；正常时可以很轻 |
| P2 | 数据总览七块 `#ov-seven` | 中等，可扫描但不必逐一读 |
| P3 | 数据日条 / 研判 / 策略榜 / 页脚 | 辅助，低对比、小字号即可 |

---

## 2. 文件地图：改哪个文件影响什么

| 文件 | 管什么 | 建议 |
|---|---|---|
| `assets/tokens.css` | **5 套主题的配色**（`--bg/--card/--t1/--acc…` 覆盖） | 换肤主战场 |
| `assets/ui_common.css` | **通用组件**（card / grid / badge / btn / banner / table） | 改版式主战场 |
| `index.html` 的 `<style>`（第 9–133 行，文件头那个） | **本屏专属组件**：`.ov7` 七块、`.fresh` 数据日条、`.brief` 研判、`.sv` 策略榜、`#ov-theme` 皮肤按钮 | 只改这几个组件时才动这里 |
| `index.html` 的 `<script>`（第 301 行起） | 取数 + 填值 + 组装 HTML 字符串 | **只读不改**（要改也只能改里面拼出来的 class，不能改 id / 数据键） |
| `assets/nav_common.js` | 十屏共用导航壳（`SNAV_CSS`）+ `UI` 工具集（`esc/api/mount`） | 改导航样式就在这里；href/key 已离线化 |
| `assets/offline-theme.js` | 九屏的统一换肤按钮（总览页用自带 `#ov-theme`） | 要统一按钮样式，这里 + 总览内联那段都要改 |
| `assets/snapshot.js`、`assets/offline-shim.js` | 数据与管路 | **禁改** |

> 一句话记法：**颜色去 tokens，零件去 ui_common，本屏特产在 index.html 的 style 块。**

> **你的改动是安全的**：`tools/build.py` 默认不覆盖已存在的 `assets/*.css`，也会检测页面被手改后拒绝重建（须显式 `--keep-pages` 或 `--force`）。唯一会冲掉你工作的命令是 `--sync-assets`，别随手加。
> **改完要出迁移版**：跑 `tools/bundle.py`，它会把十屏 + 快照压成 `纳佳看板-单文件版.html`。这个产物里的 css/JS 是内联副本，不要直接编辑它。

---

## 2.5 十屏速查（全站版）

| 导航 | 离线文件 | 这屏在回答什么 | 主要接口 | 主体锚点 / 零件 |
|---|---|---|---|---|
| 总览 | `index.html` | 今天要不要动手 | `/api/overview`、`/api/loop/quality`、`/api/probes/latest` | `.page-head`、`#ov-seven`、`.ov7`、`.brief`、`.sv` |
| A 因子挖掘 | `mining.html` | 任务跑到哪一轮、因子过没过闸门 | `/api/a/tasks`、`/api/a/round`、`/api/factor/analyze` | 任务列表 + 运行进度 + 因子表 |
| B 通达信转换 | `convert.html` | 公式翻译成了什么、校验过没过 | `/api/b/parse`、`/api/b/translate`、`/api/b/verify` | 输入 / 输出双栏 + 报告 |
| C 盘感转策略 | `pitch.html` | 口述变成 config 了吗 | `/api/c/types`、`/api/c/preview`、`/api/c/methods` | 类型选择 + 问答 + 配置预览 |
| D 风控网关 | `risk.html` | 九步传导链走到哪、指令表长什么样 | `/api/d/config`、`/api/d/preview`、`/api/exposure/*` | 参数组 + 传导链 + 指令表 |
| E 绩效复盘 | `review.html` | 三通道入账对不对、干预批没批 | `/api/e/report`、`/api/e/interventions` | 报表 + 审批列表 |
| P 参数台 | `params.html` | 66 项参数的三处真源一致吗 | `/api/params/tiers`、`/api/params/six`、`/api/params/graph` | 参数网格 + 风险条 + 变更历史 |
| 控 控制台 | `admin.html` | 全链路巡检、参数总控 | `/api/admin/inspect`、`/api/admin/pipeline`、`/api/runs` | 巡检卡 + 流水线 |
| T 运行追踪 | `trace.html` | 每一步用了哪些参数 | `/api/trace`、`/api/trace/runs` | 追踪表 |
| ? 说明 | `help.html` | 术语与版本 | 静态文本（无接口） | 文档流 |

### 十屏共用的两个东西

1. **左侧导航**在 `assets/nav_common.js` 的 `SNAV_CSS` 字符串里（固定宽约 200px；`.snav` / `.snav__link` / `.snav__tag` / `.snav__label` / `.snav__head` / `.snav__foot`）。**改一处十屏全变**，这是好事也是风险：改完要至少抽查三页。当前页高亮由 `currentKey()` 从文件名反推（`index`→总览、`mining`→A…）。
2. **右上换肤按钮**有两份实现：总览用页面内联 `#ov-theme`（第 100–117 行那套），其余九屏由 `assets/offline-theme.js` 注入同款。`offline-theme.js` 检测到 `#ov-theme` 已存在就跳过，所以总览不会变成两套；参数台（`params.html`）也自带换肤 UI，脚本按文件名跳过。**统一改样式时要改三处**（总览内联、参数台内联、`offline-theme.js`）；更省事的做法是删掉那两处内联，全部交给 `offline-theme.js`。

> 十屏的 DOM 与线上逐字一致（只把 `/static/` 路径和页内 `href` 做了相对化）。所以线上截图、线上踩坑记录都能直接拿来对。

---

## 3. 页面解剖（自上而下）

| # | 区块 | DOM 锚点 | 是什么 | 视觉权重 |
|---|---|---|---|---|
| 1 | 皮肤选择器 | `nav#ov-theme`（`position:fixed` 右上） | 5 个圆形色点，点了立刻换肤 | 低（但要够得着，命中区 ≥24px） |
| 2 | 页眉 | `header.page-head` | 见下方拆解 | **P0** |
| 2a | 面包屑 | `.crumb` | 一行灰字「只读屏 · 三十秒内知道今天要不要动手」 | 最低 |
| 2b | 标题 + 模式 | `h1` + `#ov-mode`（`.badge--plain`） | 「总览」+ 模式徽章（live / dry / 暂无） | 高 |
| 2c | 一句话结论 | `#ov-headline` | 今天该不该动手的全屏最重要一句 | **最高** |
| 2d | 右侧事实条 | `.page-head__right` 内 6 个 `.pill-note` | 数据日 / 最近产物 / 最旧落后天数 / 今日有数据块数 / 快照号 / 数据源 | 低（信息密度高，必须压得住） |
| 3 | 探针红灯 | `#nf65-f-red-banner[role="alert"]` | 探针不绿时的告警条；`data-tone` 控制配色 | **P1**，出事时最高 |
| 4 | 策略供给三数 | `#nf77-supply-trio` | 包目录 24 / 不同配置 20 / 策略 3 类 | 中 |
| 5 | 质量闸门 | `section.card#ov-quality` | 三行：探针 31/34 GREEN · 裁定已执行 27/27 · 调优前置 TU_READY | **P1** |
| 6 | 数据总览七块 | `#ov-seven` > 7 × `article.ov7` | 今日建议 / 事件 / 事件分析 / 策略运行 / 策略简述 / 今日市场数据 / 市场数据分析 | P2 |
| 7 | 数据日条 | `#ov-fresh` > `.fresh` | 「数据日 2026-12-03 应收 2026-12-03 落后 0 个交易日，可用于当日决策」 | 中（是可信度锚点） |
| 8 | 今日研判 | `#ov-brief` > `.brief` | 未生成时是说明 + 「生成研判」按钮；生成后是三段结论 | P3 |
| 9 | 策略榜 | `#ov-strategy-verdict` > `.sv` | 每个策略配置一张小卡：健康 / 权限受限 / 预览 / 已失效 + 夏普/回撤/胜率 | P2 |
| 10 | 今日四 KPI | `#ov-today-kpi.grid--4` | 四张关键指标（数据空时无内容） | P2 |
| 11 | 既有监控 | `.legacy-head` + `#ov-kpi` + 今日行情 / 告警 | 老版监控，保留兼容 | P3 |
| 12 | 资金流向 | `section.card` > `#ov-flow` | 流入流出条 | P3 |
| 13 | 七屏流转状态 | `#ov-pipeline.grid--3` | 七屏各自跑到哪一步 | P3 |
| 14 | 页脚 | `footer.card` > `.banner--info` | 「本屏只读」说明 + 数据来源 tag + 术语入口 | 最低 |

### 三个必须知道的行为

- **空则不渲染**：`#ov-banner:empty`、`#ov-fresh:empty`、`#ov-brief:empty`、`#ov-strategy-verdict:empty` 都是 `display:none`。数据没有时整块消失，不是排版塌了。
- **过期则整体降级**：带 `data-stale-hide` 的元素在 `body.is-stale` 时变 `opacity:.4` + 灰度 + 禁点。这是「别拿旧数据决策」的防线，别把它改成常驻可见。
- **七块卡的来源徽标**：每个 `.ov7` 底部 `.ov7__src` 写着数据来源（如 `d/out/<date>/health_report.json`）。缺失时整块加 `.ov7--missing`，来源文字变黄。**这块的诚实性比好看重要。**

---

## 4. 令牌系统

两套令牌并存，**这是有意的，不是历史遗留**（`ui_common.css` 头注里写明了，别"顺手统一"）：

### 4.1 页面令牌（`ui_common.css` 的 `:root`，14 个）

| 组 | 令牌 | ink 值 | 用途 |
|---|---|---|---|
| 背景 | `--bg` | `#0A0C0B` | 页面底 |
| | `--card` | `#111614` | 卡片底 |
| | `--head` | `#0E1210` | 卡片头/次级底 |
| 线 | `--line` | `#1F2724` | 主边框 |
| | `--line2` | `#2B3531` | 次边框/分隔 |
| 文字 | `--t1` | `#E9EDE9` | 主文字 |
| | `--t2` | `#A8B3AD` | 次文字 |
| | `--t3` | `#6D7873` | 辅助/单位 |
| 语义 | `--ok` | `#35E08A` | 正常 |
| | `--warn` | `#FFA630` | 待人工/降级 |
| | `--bad` | `#FF5C7A` | 故障/冻结 |
| | `--link` | `#C9F16A` | 链接/强调文字 |
| 品牌 | `--p1` | `#8FD9C8` | 主品牌色（按钮底、强调边） |
| | `--p2` | `rgba(201,241,106,.13)` | 品牌浅底 |
| 阴影 | `--shadow` | 内高光 + 8/24 外阴影 | 卡片浮起 |

### 4.2 布局与排版（同一 `:root`）

| 令牌 | 值 | 说明 |
|---|---|---|
| `--r-sm` / `--r` / `--r-lg` | 4 / 8 / 12 px | 小圆角 / 常规 / 大 |
| `--gap` | 16px | 栅格间距（也是 `.wrap` 左右内边距） |
| `--pad` | 20px | 卡片内边距 |
| `--nav-h` | 52px | 导航高（离线版无导航，仍被引用） |
| `--maxw` | 1280px | 版心最大宽 |
| `--fs` | 14px | 正文（数据密集屏故意比 tokens 的 12.5 大） |
| `--font` | 系统栈（Segoe UI / 微软雅黑 / 苹方） | 正文 |
| `--mono` | Cascadia / Consolas / SFMono | 数字与代码，配 `font-variant-numeric: tabular-nums` 保证对齐 |
| `--dur-fast` / `--dur` / `--ease` | 120ms / 160ms / `cubic-bezier(.32,.72,0,1)` | 动效 |

### 4.3 主题令牌（`tokens.css`，皮肤用）

`--acc`（主色）、`--acc-fg`（主色上的前景）、`--acc-fg-strong`、`--acc-thumb`（滑块把手）、`--acc-soft`、`--acc-line`、`--acc-a07…a45`（同色多档透明度）、`--sem-up` / `--sem-down` / `--sem-warn` / `--sem-danger` / `--sem-ok` / `--sem-idle`、`--banner-*`（4 个横幅色）、`--danger-a10…a55`、`--warn-a*`。

> 改配色时**同时改两处**：`ui_common.css` 的 `:root`（渲染用）+ `tokens.css` 对应主题块（换肤用）。只改一处 = 「默认看着对，一换肤就崩」。

---

## 5. 五套主题

| id | 名称 | 底 | 主色 | 气质 | 适合 |
|---|---|---|---|---|---|
| `ink` | 墨 | `#0A0C0B` 黑绿 | `#C9F16A` 黄绿 | 冷静、终端感 | 默认，长时间盯屏 |
| `neon` | 霓虹 | `#07080C` 近黑 | `#7654FA` 紫 | 强刺激、赛博 | 演示 / 大屏 |
| `tool` | 工具 | `#F6F7F9` 灰白 | `#4F46E5` 靛 | 中性、克制 | 白天办公灯环境 |
| `paper` | 纸 | `#FAFAF8` 米白 | `#534AB7` 紫 | 温和、阅读感 | 打印 / 汇报 |
| `ocean` | 海 | `#070B14` 深蓝 | `#5AA9FF` 蓝 | 沉静、专业 | 深色偏好 |

**硬规则（上一轮真踩过的坑）**：浅色主题（`tool` / `paper`）必须**显式**定义 `--head` / `--link` / `--p1` / `--ok` / `--bad` 这 5 个，不许靠继承。继承过来的是深色值 → 卡片头变黑底黑字（实测对比度 1.06:1，等于不可读）。深色主题可以继承。

### 加一套新主题（4 步）

1. `tokens.css` 末尾照抄一个现有块，改 `--bg/--card/--t1/--t2/--t3/--acc/--acc-fg`；**若是浅色，再显式给 `--head/--link/--p1/--ok/--bad`**。
2. 线上版还要在 `quant/ui/api/pref.py` 的 `THEMES` 注册（离线版则是重跑 `tools/build.py` 让 `/api/theme/list` 带上它）。
3. 按钮会自动出现（`#ov-theme` 按清单渲染，不用改 HTML）。
4. 用 `quant\scripts\check_theme_contrast.py` 验对比度；正文 ≥4.5、辅助 ≥3.0。

---

## 6. 组件清单（可复用零件）

### 布局
| 类 | 作用 |
|---|---|
| `.wrap` | 版心：`max-width:1280` + 居中 + `padding:20px 16px 64px` |
| `.grid` + `--2/--3/--4` | 等分栅格，`gap:16px` |
| `.grid--main` | 320px 侧栏 + 内容 |
| `.grid--split` | 1:1 两栏 |
| `.row` / `.spacer` | 横排 / 推开右侧 |
| `.center` | 居中容器 |

### 卡片
| 类 | 作用 |
|---|---|
| `.card` | 主容器：底 `--card` + 1px `--line` + `--r` 圆角 + `--shadow` |
| `.card--accent` | 边框换 `--p1` |
| `.card--muted` | 底换 `--head`（弱化卡） |
| `.card__head` | 卡头：底 `--head` + 下边框 + `h2` |
| `.card__head-right` | 卡头右对齐小字（来源/单位） |
| `.card__body` / `--tight` | 内容区 `padding:20px` / `12px` |
| `.card__foot` | 卡脚 |

### 状态与标签
| 类 | 语义 |
|---|---|
| `.badge` | 基础徽章（带前置点） |
| `.badge--draft` 绿 | 草稿/进行中 |
| `.badge--official` 蓝 | 正式 |
| `.badge--pending` 黄 | 待人工 |
| `.badge--frozen` 红 | 冻结 |
| `.badge--plain` | 去掉前置点（纯文字徽章） |
| `.tag` / `.tag--line` | 小标签 / 描边小标签 |
| `.pill-note` | 页眉那种灰色小事实条（12px `--t3`） |
| `.crumb` | 面包屑（12px `--t3`） |
| `.tab-count` | 计数小角标 |

### 按钮
`.btn` 基础；`--primary`（`--p1` 底）、`--danger`（红描边）、`--ghost`（无底，`--link` 字）、`--sm`、`--block`。

### 提示条
`.banner` + `--info / --ok / --warn / --danger / --sticky`；内部 `.banner__title` / `.banner__body`。页脚那条「本屏只读」就是 `banner--info`。

### 数据展示
`.bar` / `.bars`（横条进度）、`.chart` / `.chart-legend`、`.empty`（空态）、`.errbox`（错误态）、`.code` / `.code-line`、`.divider-v`。

### 本屏专属（在 `index.html` 的 `<style>` 里）
| 类 | 区块 |
|---|---|
| `.ov7` / `.ov7__h` / `.ov7__id` / `.ov7__body` / `.ov7__src` | 数据总览七块 |
| `.fresh` / `.fresh--ok/warn/stale` / `.fresh__dot` / `.fresh__k` | 数据日条 |
| `.brief` / `.brief__top/t/v/tag/sec/h/item/lv/ph/raw` | 今日研判 |
| `.sv` / `.sv__grid` / `.sv__row` / `.sv__name` / `.sv__verdict` / `.sv__metric` / `.sv__why` / `.sv--broken/degraded/healthy` | 策略榜 |
| `#ov-theme button` | 皮肤圆点（24px 命中区，主色预览） |

---

## 7. 禁区

### 7.1 不能改的 id（脚本按 id 写值）

`ov-headline` `ov-mode` `ov-asof` `ov-artifact` `ov-worst` `ov-today-count` `ov-snapshot` `ov-source`
`nf65-f-red-banner` `nf77-pkgs` `nf77-sha` `nf77-types` `ov-quality-body` `ov-quality-src`
`ov-advice` `ov-events` `ov-event-analysis` `ov-strategy-run` `ov-strategy-brief` `ov-market` `ov-market-analysis`
`ov-fresh` `ov-banner` `ov-brief` `ov-strategy-verdict` `ov-today-kpi` `ov-kpi` `ov-flow` `ov-pipeline` `ov-src-tag` `ov-ts`

→ 需要换结构？**保留 id，换外层 class**。这是唯一安全改法。

### 7.2 不能删的属性

`role="alert"`（无障碍朗读）、`aria-label`（区块名）、`aria-pressed`（皮肤按钮选中态）、`data-src`（来源徽标）、`data-stale-hide`（过期降级）、`data-tone`（告警配色）、`data-theme`（当前主题）。

### 7.3 三个别自作聪明

- **红涨绿跌**：`.num-up` 红、`.num-down` 绿。
- **`@keyframes` 只许出现在 `ui_common.css`**（项目规则 2）。
- **`--head` 别删**。它存在的原因是卡片头要和卡片底区分；深色主题里两者只差 6 个色阶，这个细节是刻意的。

---

## 8. 验收（改完自己过一遍）

1. **十屏全部点一遍**：导航十项逐个打开，确认没有 404、没有整页空白。当前页高亮要跟着走（总览 / A / B / C / D / E / P / 控 / T / ?）。
2. **主题覆盖**：总览页用 `?theme=ink|neon|tool|paper|ocean` 各截一张（只预览、不写盘）；再挑两屏（建议参数台、风控网关）切 `paper` 看浅色是否漏了令牌。
3. **三档宽度**：1280（版心满）、1100（断点 `max-width:1100px`）、720（断点 `max-width:720px`，栅格塌成单列）。第二档以上不该出现横向滚动条。
4. **对比度自查**：正文 ≥4.5:1、辅助 ≥3.0:1。尤其看浅色主题的卡片头、链接、黄/绿语义色。
5. **空态别躲**：把 `snapshot.js` 里某个接口删掉再看 —— 页面应显示「无法判定」而不是空白或假数。（改完记得复原）
6. **中文不换行错位**：总览 `.pill-note` 那排 6 个事实条在 1100px 下最容易挤成两行。
7. **迁移版**：跑 `tools/bundle.py` 后双击 `纳佳看板-单文件版.html`，顶栏十个页签 + 页内十项导航都要能切；在一屏换肤后切到另一屏，主题要跟着变（靠 `storage` 事件同步）。

---

## 9. 六个改造配方

| 想做的 | 改哪里 | 具体 |
|---|---|---|
| 换主色 | `tokens.css` 各主题 `--acc` + `ui_common.css` `--p1` | 两处同步；顺带看 `--p2`（浅底）和 `--acc-soft` |
| 加大呼吸感 | `ui_common.css` 的 `--pad` / `--gap` | 20/16 → 24/20；`--maxw` 若跟着加到 1360，注意七块会变 5 列 |
| 换字体 | `--font` / `--mono` | 数字列一定保留 `tabular-nums`，否则金额对不齐 |
| 七块改 3 列 | `index.html` 第 123 行 `#ov-seven .ov7-grid` | `minmax(280px,1fr)` → `minmax(360px,1fr)` 即自然变 3 列 |
| 一屏更聚焦 | `#ov-seven` 之后加 `display:none` 到区块 11–13 | 只留 P0–P2；但**别删 DOM**，脚本还在往里写 |
| 皮肤按钮换形态 | `index.html` 内 `#ov-theme button` 那段 | 现在是有主色的圆点 + 24px 命中区；要改胶囊/色块都行，保留 `data-t` 和 `aria-pressed` |

---

## 10. 交付前一句话

改完请在提报里写清：**改了哪个文件、哪几行、影响哪几屏、哪套主题、验过哪几档宽度**。
只说"优化了视觉"的改动，下一轮没人敢合并。
