# 纳佳看板 · 离线版

一个**不依赖任何服务**的静态看板：双击 `index.html` 就能看，用 `file://` 打开即可，不需要 Python、不需要 8877 端口、不需要 DSH。

用途：给视觉/设计迭代用（改配色、改版式、改信息层级），不必担心把线上工作台改坏。

---

## 怎么用

| 动作 | 做法 |
|---|---|
| 打开 | 双击 `index.html`（或拖进浏览器） |
| 换主题 | 右上角 5 个圆点；选择记在 `localStorage`，下次打开还在 |
| 指定主题直接开 | `index.html?theme=paper` 之类；**这只预览，不写盘** |
| 改样式 | 改 `assets/ui_common.css`（组件层）/ `assets/tokens.css`（配色层）刷新即见 |
| 更新数据 | 跑 `quant\.venv\Scripts\python.exe offline-board\tools\build.py`（需 8877 在跑） |
| 既改样式又要更新数据 | `build.py --keep-index` —— 只重抓数据，保留你改过的 `index.html` |
| 拉线上最新样式 | `build.py --sync-assets` —— **会覆盖你在 `assets/` 里的改动**，谨慎 |
| 拷走 | 整个 `offline-board/` 目录复制到任何机器，直接开 |

---

## 目录

```
offline-board/
  index.html                 页面（派生自 quant/ui/static/pages/overview.html）
  assets/
    ui_common.css            组件层：card / grid / badge / btn / banner …（主战场）
    tokens.css               配色层：5 套主题的令牌覆盖（主战场）
    snapshot.js              【禁改】数据快照，9 个接口的服务端原始响应
    offline-shim.js          【禁改】fetch 拦截层，把 /api/* 指到 snapshot.js
    nav_common.js            导航壳 + UI 工具集（侧栏已关，见文件内 OFFLINE-GUARD）
    probe_banner.js          顶部红灯横幅（读 /api/probes/latest）
    job_history.js           作业历史渲染（本屏未用到）
  docs/
    ART-BRIEF.md             ← 视觉改造手册，美术从这里开始
    screenshot-ink.png       当前 ink 主题整页参照图
  tools/
    build.py                 重新生成 index.html + snapshot.js
```

---

## 和线上版的差异（只有这 5 处，别当成 bug）

1. **去掉了左侧导航栏**。单屏不需要；`index.html` 里加回 `<div data-nav></div>` 即恢复（但 NAV 只剩「总览」一项）。
2. **数据是快照**，右下角有「离线快照 · 时间」角标。它不是实时数。
3. **/api 请求走本地快照**，未收录的接口返回 503 + 明确说明，页面按自己的「无法判定」分支渲染 —— 不编假数。
4. **写操作不落盘**（`/api/pref` 例外，只写 localStorage）。点「生成研判」这类按钮会失败，属预期。
5. **关掉了「问 dsh」对话条**（`loadAsk` 需要后端）。

---

## 再加接口的步骤

编辑 `tools/build.py` 顶部的 `ENDPOINTS`，加一行路径，重跑即可。抓不到会被记为 `[SKIP]`；标 `True` 的（必需项）抓不到会直接报错退出，不会静默留空。

## 重跑会覆盖 index.html（已加护栏）

`build.py` 生成的是整份页面。为了不把美术改的东西冲掉，它会比对 `index.html` 的指纹：

- 没改过 → 正常覆盖；
- 改过 → **停下来报错**，并给两条路：`--keep-index`（保留页面、只更新数据）或 `--force`（确认丢弃页面改动）。

指纹记在 `.build-manifest.json`，别手删 —— 删了等于"改过也不拦"。

`assets/` 同理：`build.py` **默认不覆盖已存在的文件**，所以美术改的 css 是安全的；要拉线上最新版必须显式 `--sync-assets`。

## 一句话提醒

`assets/snapshot.js` 是数据、`assets/offline-shim.js` 是管路。这两个文件改坏了页面会显示「取不到」，不是显示错数 —— 但也别改。要改去看 `docs/ART-BRIEF.md`。
