# 纳佳工作台 · 离线全站

**十屏全在里面。** 双击 `index.html` 进入总览，左侧导航十项全能点，不需要 Python、不需要 8877 端口、不需要 DSH，也不需要网络。

用途：给视觉/设计迭代用（改配色、改版式、改信息层级），不必担心把线上工作台改坏。

**要迁移到别的电脑、只想带一个文件？** 用 `纳佳看板-单文件版.html`（约 2.5 MB），十屏 + 43 接口快照 + 五主题全塞进一个 HTML，拷走双击即可，连文件夹都不用带。详见下方「单文件版」一节。

---

## 单文件版（迁移用）

| 项 | 说明 |
|---|---|
| 文件 | `纳佳看板-单文件版.html`（**2.5 MB，单文件，零外部依赖**） |
| 打开 | 拷到任意电脑双击；顶栏十个页签可切，页内左侧导航同样可点 |
| 换肤 | 任意页右上角圆点；五个 iframe 之间主题自动同步 |
| 定位页签 | URL 尾部 `#/mining` 等可直接进指定屏（`#/index` 是总览） |
| 生成 | `quant\.venv\Scripts\python.exe offline-board\tools\bundle.py` |
| 何时重跑 | 跑过 `build.py`（数据/页面变了）或美术改完 css 之后 |

**为什么是单文件却不臃肿**：十屏用 `iframe srcdoc` 各自独立渲染（CSS/脚本/id 不会互相污染），但 43 接口的快照只在父文档放一份，子 iframe 通过 `window.parent.__NJ_SNAP__` 读取。所以是 2.5 MB 而不是 10×897KB。

**限制**：父文档顶栏固定深色（不跟主题换）；页内「新窗口」类跳转被拦住，避免跳出这个 HTML。这两条是有意为之。

---

## 怎么用

| 动作 | 做法 |
|---|---|
| 打开 | 双击 `index.html`；左侧十屏自由切换 |
| 换主题 | 任意页右上角 5 个彩色圆点；选择记 `localStorage`，全站生效 |
| 指定主题预览 | `index.html?theme=paper`（**不写盘**） |
| 改样式 | `assets/ui_common.css`（组件层）/ `assets/tokens.css`（配色层），刷新即见 |
| 更新数据 | `quant\.venv\Scripts\python.exe offline-board\tools\build.py`（需 8877 在跑） |
| 既改样式又更新数据 | `build.py --keep-pages` —— 只重抓数据，保留你改过的十个页面 |
| 拉线上最新样式 | `build.py --sync-assets` —— **会覆盖你在 `assets/` 里的改动**，谨慎 |
| 拷走 | 整个 `offline-board/` 目录复制到任何机器，直接开 |

---

## 十屏一览

| 导航 | 文件 | 这屏干什么 |
|---|---|---|
| 总览 | `index.html` | 今天要不要动手（首页） |
| A 因子挖掘 | `mining.html` | 建任务 · 跑轮次 · 过五闸门 |
| B 通达信转换 | `convert.html` | 公式 → 代码 → 校验 |
| C 盘感转策略 | `pitch.html` | 口述 → config.json |
| D 风控网关 | `risk.html` | 九步传导链 → 指令表 |
| E 绩效复盘 | `review.html` | 三通道入账 · 干预审批 |
| P 参数台 | `params.html` | 66 项参数 · 三处真源 |
| 控 控制台 | `admin.html` | 全链路巡检 · 数据流 · 参数总控 |
| T 运行追踪 | `trace.html` | 每步用了哪些参数 |
| ? 说明 | `help.html` | 术语表 · 版本说明 |

---

## 目录

```
offline-board/
  index.html / mining.html / convert.html / pitch.html / risk.html
  review.html / params.html / admin.html / trace.html / help.html
  assets/
    ui_common.css            组件层：card / grid / badge / btn / banner …（主战场）
    tokens.css               配色层：5 套主题的令牌覆盖（主战场）
    nav_common.js            十屏共用导航 + UI 工具集（已改相对 href/key）
    offline-theme.js         九屏的统一换肤按钮（overview 用自带那套）
    snapshot.js              【禁改】43 个 GET 接口的原始响应，约 897KB
    offline-shim.js          【禁改】fetch 拦截层，把 /api/* 指到 snapshot.js
    probe_banner.js / job_history.js / pkg_gate.js
  docs/
    ART-BRIEF.md             ← 全站视觉改造手册，美术从这里开始
    screenshot-ink.png       总览 ink 主题参照图
  tools/
    build.py                 重新生成十屏 + snapshot.js
    bundle.py                把十屏 + 数据压成单文件 HTML（迁移用）
  纳佳看板-单文件版.html       ← 拷走这一个文件就能看全部十屏
  .build-manifest.json       页面指纹（防手改被静默覆盖）
```

---

## 和线上版的差异（只有这 5 处，别当成 bug）

1. **数据是快照**，右下角有「离线快照 · 时间」角标；43 个 GET 接口在生成时抓一次，之后不再变。
2. **写操作不落盘**：点「开始轮次」「应用预设」「生成研判」等按钮会收到明确的离线失败提示。这是对的 —— 离线版不能真的跑作业。
3. **/api 请求走本地快照**：快照未收录的接口返回 503 + 说明缺什么，页面按自己的「无法判定」分支渲染，不编假数。
4. **关掉了「问 dsh」对话条**（它要后端）。
5. **导航 href 改成相对文件名**（`index.html` 等），否则 `file://` 下点导航会跳到磁盘根目录。当前页高亮改由文件名反推（`nav_common.js` 里的 `currentKey()`）。

除了这五处，页面 DOM、脚本、样式与线上逐字一致。

---

## 再加接口的步骤

编辑 `tools/build.py` 顶部的 `ENDPOINTS` 列表加一行路径，重跑。抓不到会记 `[SKIP]`；`CORE` 集合里的核心接口抓不到会直接报错退出，不会静默留空。

## 护栏（别手删 `.build-manifest.json`）

- **页面**：手改过就拒绝覆盖，必须显式 `--keep-pages`（保页面）或 `--force`（认了）。
- **assets**：默认不覆盖已存在文件，美术改的 css 安全；要同步线上必须显式 `--sync-assets`。
- 专门保护这两条，是因为上一版差一点就把两天的设计改动冲掉。

## 一句话提醒

`assets/snapshot.js` 是数据、`assets/offline-shim.js` 是管路，都别改。样式和版式见 `docs/ART-BRIEF.md`。
