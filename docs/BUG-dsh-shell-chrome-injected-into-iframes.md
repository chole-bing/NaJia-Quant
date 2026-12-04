# BUG 报告：DSH 壳的标题栏脚本注入进了所有子 frame（iframe），每个被嵌入页面顶部被盖 36px

> 提交方：纳佳量化工作台（宿主页面，`http://127.0.0.1:8877`）
> 接收方：Deepseek Harness EAC 壳 / sidecar 维护方
> 环境：EAC 6.0.1-full，Windows，WebView2
> 结论：**壳侧 bug（代码级已定位），宿主页面无责。** 需重新构建 `dsh-eac-shell.exe` 才能真修。

---

## 0. 一句话

`sidecar/bridge.js` 的 `injectChrome()` 没有任何 frame 守卫，被 document-start 注入后在**每一个子 frame**里都新建一条 36px 的自绘标题栏（`position:fixed; inset:0 0 auto; z-index:2147483000`），把宿主页面（我们嵌在插件 iframe 里的看板）顶部 36px 直接盖住。

---

## 1. 现象

在 DSH 中打开插件「纳佳看板」（插件内是 `iframe` 指向 `http://127.0.0.1:8877/`），窗口截图 1698×1019，竖向按颜色分段实测：

| y 区间（px） | 段高 | 采样色值 | 实际是什么 |
|---|---|---|---|
| 0 – 32 | 32 | `rgb(65,71,82)` | 壳自己的系统标题栏（Windows 原生 `decorations(false)` 后自绘的第一条） |
| 32 – 74 | 42 | `#0E1210` | 插件浮层条（我们自己的：页签名 + 连接状态） |
| **74 – 110** | **36** | **`rgb(71,77,89)`** | **幽灵标题栏：图标 + `Deepseek Harness EAC` + `v0.8.1` + − ⧉ ✕** |
| 111 – 1019 | 908 | `rgb(246,247,249)` | 才是被嵌入的页面 |

74 正好是我们 iframe 的 top。也就是说这条 36px 的栏**画在 iframe 自己的文档里**，钉在 iframe 视口顶部。

后果：宿主页面本该在最顶部显示的一行说明文字（`只读屏 · 三十秒内知道今天要不要动手`）被完全遮住。用户看到的是「页面显示不全」。

### 已排除「宿主页面自己溢出/被裁」这条

同一页面用无头 Chromium 在 iframe 宽度（1690）下渲染：

- `document.documentElement.scrollWidth === clientWidth === 1675` → 横向溢出 **0px**
- 溢出元素 / 被 `overflow` 裁掉的元素计数 **0 / 0**
- `.wrap` 版心 `301.5 → 1581.5`（宽 1280，等于设计 `--maxw`），卡片右边框落在 1566，与版心对齐
- 无横向滚动条；底部四列栅格完整

结论：宿主页面布局正常，被遮的是顶部 36px，不是右侧被裁。

---

## 2. 根因 A（主因）：`injectChrome()` 缺 frame 守卫

文件：`E:\Deepseek Harness\EAC-6.0.1-full\sidecar\bridge.js`（89,604 B，2026-10-31 15:45）

```js
// L29-31
(function () {
    var BAR_ID = '__dsh_desktop_chrome__';
    var BAR_HEIGHT = 36;

// L1536-1545
    function injectChrome() {
        if (document.getElementById(BAR_ID))
            return;                                  // ← 仅同文档去重
        injectUiSkin();
        nameUiSkinAnchors();
        document.documentElement.setAttribute('data-dsh-title-bar-height', String(BAR_HEIGHT));  // ← 也污染子 frame
        var bar = document.createElement('div');
        bar.id = BAR_ID;
        bar.setAttribute('data-region', 'top-sidebar');
        ...
        document.body.appendChild(bar);              // L1558

// L1605-1610
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', injectChrome);
    }
    else {
        injectChrome();                              // ← 无条件执行，不看自己在哪一层
    }
```

样式来自皮肤包 `ui-skin-manager\system.default-2.0.0.dshpack.tar` →
`packages/system-default/regions/top-sidebar/styles.css:4-7`：

```css
  position: fixed;
  inset: 0 0 auto;
  z-index: 2147483000;
  height: 36px;
```

三个事实叠起来即成立：

1. 该脚本由壳以 WebView2 的 **document-start** 方式注入，该机制对**每一个 frame** 都执行，无法按 frame 限定；
2. 守卫是 `document.getElementById(BAR_ID)`，**跨文档时天然为 null**，所以 iframe 里必然会再建一条；
3. 它 `position:fixed; inset:0 0 auto` 钉在**子 frame 自己的视口**顶端 → 正好压在宿主页面第 0 行。

### 旁证：两条栏色值差 6 个色阶，不是同一张图重贴

壳文档里有 `html.eac-shell`，子 frame 的文档没有。同一份 `styles.css` 在两种上下文里解析出的 `var(--dsw-alias-*)` 回退值不同，于是壳内那条是 `rgb(65,71,82)`、iframe 里那条是 `rgb(71,77,89)`。**色差本身就是「它跑在两个不同文档里」的物证。**

### 第二层污染（不只是视觉）

`L1542` 那行 `setAttribute('data-dsh-title-bar-height', '36')` 在子 frame 里也执行了。这是壳和页面之间的公开契约属性：任何据此给顶部留白/算高度的宿主页面，会在自己的 iframe 里读到**一个不该存在的 36px**，导致顶部多留白 36px（对我们的页面目前只表现为被遮，但对做 `padding-top: calc(attr)` 的页面会直接错位）。

### 次要写操作（在子 frame 里基本空转，但语义上不该发生）

`injectUiSkin()` / `nameUiSkinAnchors()` / `initPopupRescue()` 同样无守卫。实测影响很小——`nameUiSkinAnchors()` 的 `hostPage` 判据是 `!classList.contains('eac-shell') && !!document.getElementById('root')`，我们的文档没有 `#root`，选择器也基本不匹配，所以几乎没有副作用。但这属于「对第三方文档的写操作」，应一并加守卫。

---

## 3. 根因 B（次生，更隐蔽）：`viewport-beat` 从子 frame 上报 `src:'main'`

```js
// L1613-1637
    // win.viewport-beat 由壳层本地拦截：WebView2 在窗口尺寸/DPI 变化事件被吞
    // （副屏拔插、DPI 切换、启动期阻塞）时视口停留在旧尺寸 …… 壳层比对该报文
    // 与窗口实际尺寸，超差即重申 webview bounds 自愈。
    (function () {
        var beat = function () {
            send('win.viewport-beat', {
                w: window.innerWidth,
                h: window.innerHeight,
                dpr: window.devicePixelRatio || 1,
                src: 'main',                       // ← 子 frame 也自称 main
            });
        };
        beat();
        setInterval(beat, 5000);
        ...
```

子 frame 里 `window.innerWidth/Height` 是 **iframe 的**尺寸（本例 1690×945），而壳拿它跟**真实窗口**（1707×1019）比对，"超差即重申 webview bounds"。

后果：只要宿主页面的 iframe 尺寸窗口不一致（几乎总是），壳会**每 5 秒**判定一次尺寸漂移并重申 webview bounds。轻则无感，重则在窗口 resize / DPI 切换 / 副屏拔插时与真实自愈逻辑互相打架，出现抖动或反复重排。

这条比 A 更值得一起修：A 是"看得见的遮挡"，B 是"看不见的每 5 秒一次的错误信号"。

---

## 4. 为什么「改磁盘上的 bridge.js」无效

```bash
$ grep -a -c "__dsh_desktop_chrome__" dsh-eac-shell.exe
2
```

脚本是**编进 exe 的**（document-start 注入内容由 Rust 侧内嵌，不读磁盘那份 `sidecar/bridge.js`）。而且 exe 的 mtime（10-31 15:44）早于 bridge.js（10-31 15:45）。

→ **必须改源码重新构建，改磁盘文件等于没改。** 这也是我们在宿主侧只能做 CSS 兜底的原因。

---

## 5. 修复方案

### 5.1 必须先明确一件事

WebView2 的 `AddScriptToExecuteOnDocumentCreated` **没有** per-frame 限定参数（`FrameNavigationStarting` 只能拦导航，不能选择性地不注入脚本）。所以**唯一可行路径是在脚本内部自守卫**，不要在调用侧找开关。

### 5.2 方案一（推荐，最小改动）：IIFE 顶部整段 return

```js
(function () {
    if (window.top !== window) return;   // ← 新增这一行
    var BAR_ID = '__dsh_desktop_chrome__';
    var BAR_HEIGHT = 36;
```

改动 1 行，A 和 B 同时消失（标题栏、`data-dsh-title-bar-height` 投毒、`viewport-beat` 假 `src:'main'`、所有 DOM 写操作，全在这一行之后）。

**需要壳方评估的副作用**：iframe 里将不再有 `window.dshDesktop`。如果插件 iframe / 侧栏浏览器 guest 有依赖 `dshDesktop.*` 的用法，请改走方案二。据我们了解 `dshDesktop` 的契约面（`windowControls` / `boot.state` / `browser` 租约）都只对主文档有意义，但这一点你们比我们清楚。

### 5.3 方案二（保守，只掐 UI 与心跳，保留 iframe 内契约）：三处分别守卫

```js
// ① 只要主 frame 画标题栏
function injectChrome() {
    if (window.top !== window) return;
    if (document.getElementById(BAR_ID)) return;
    ...

// ② 只要主 frame 上报视口
(function () {
    if (window.top !== window) return;
    var beat = function () { ... };
```

`injectUiSkin()` / `nameUiSkinAnchors()` / `initPopupRescue()` 如需保留在子 frame（通常不需要），各自开头加同样的守卫；不需要就一并挡掉。

### 5.4 方案三（语义更准，可与上面叠加）：复用现成的 `eac-shell` 判据

你们代码里已经有这个判据了 —— `L1426` 和 `L1436`：

```js
if (document.documentElement.classList.contains('eac-shell') || !document.getElementById('root'))
    return;                                             // syncHostThemeBoundary
var hostPage = !document.documentElement.classList.contains('eac-shell') && !!document.getElementById('root');
```

`eac-shell` 是壳给**自己文档**打的标记（exe 内命中 12 次），子 frame 的文档没有。所以：

```js
function injectChrome() {
    if (!document.documentElement.classList.contains('eac-shell')) return;   // 不是壳自己的文档就不画
    ...
```

比 `window.top !== window` 语义更准确（"我只在壳的文档里自绘窗口边框"），也不依赖 frame 嵌套关系。

> 注意执行时机：`injectChrome` 在 `DOMContentLoaded` 或立即执行时读 class，需确认 `eac-shell` 在此之前已经挂到 `documentElement` 上（既然 `syncHostThemeBoundary` 在同一条路径里用它，应该已经满足）。

### 5.5 建议顺手做的加固

1. `viewport-beat` 的 `src` 字段不要硬编码 `'main'`，改成能表达层级的真实标识（如 `window.top === window ? 'main' : 'frame:' + location.href`），壳侧对非 `main` 报文直接忽略——这样即便将来又有新的注入面，也不会污染窗口自愈逻辑。
2. 给 `injectChrome` 加一句"已在子 frame 时记录一次告警"，避免同类问题静默复现。

---

## 6. 壳方自查清单（改完请逐条过）

| # | 检查项 | 期望 |
|---|---|---|
| 1 | 主窗口 DEVTOOLS：`document.getElementById('__dsh_desktop_chrome__')` | 返回元素，`getBoundingClientRect().height === 36` |
| 2 | 在任意 iframe 页内执行同一条查询 | **`null`** |
| 3 | iframe 页内 `document.documentElement.dataset.dshTitleBarHeight` | **`undefined`** |
| 4 | 主窗口拖拽标题栏 / 最小化 / 最大化 / 关闭 | 全部正常（`armDrag(bar)` 未被破坏） |
| 5 | 主窗口 WS 帧：`win.viewport-beat` | 每 5s 一次，`w/h` 等于窗口内尺寸，`src:'main'` |
| 6 | iframe 内 WS 帧 | **不再出现** `viewport-beat` |
| 7 | 回归：副屏拔插 / DPI 切换 / 启动阻塞场景 | 仍能自愈（这是 beat 存在的原始目的，别改坏） |
| 8 | 主窗口 `data-dsh-title-bar-height` | 仍为 `36`（壳内契约不能丢） |

---

## 7. 我方已做的临时规避（壳修好后可删）

`E:\Deepseek Harness Project\纳佳量化工作台\quant\ui\static\ui_common.css` 末尾：

```css
#__dsh_desktop_chrome__ { display: none !important; }
```

- 只能命中被塞进**我方文档**的那一条（壳自己的标题栏在壳文档里，CSS 跨不过去），独立浏览器直开 `127.0.0.1:8877` 时该 id 不存在，规则空转；
- 实测（复刻注入页，headless）：`display = none`，盒子 `0×0`；同页 canary 探针证明 CSS 确实加载；standalone 1400px 回归渲染正常；
- 服务端 `Cache-Control: no-store`，无需清缓存，重开插件即生效；
- **它不能修根因 B**（`viewport-beat` 假 `src:'main'`），也不能消除 `data-dsh-title-bar-height` 投毒 —— 那两条只能壳侧修。

壳修好之后这段 CSS 可以整段删除，不删也无害。

---

## 8. 影响面

任何在 DSH 内以 iframe / guest 形式嵌入的外部页面都会中招，包括但不限于：

- 插件 iframe（我们就是这一类）；
- 侧栏浏览器的 guest 页面（`dshDesktop.browser` 租约，SYNC-006）；
- 任何内嵌文档预览 / 第三方面板。

统一表现：顶部 36px 被一条不可交互的假标题栏盖住；`data-dsh-title-bar-height` 被伪造成 `36`；`viewport-beat` 每 5s 从子 frame 上报错误尺寸。

---

## 9. 附：定位过程（便于你们复现）

1. 用户截图竖向逐像素分段，得到 32 / 42 / **36** / 908 四段；
2. 36px 段的起点 y=74 恰等于插件 iframe 的 top → 怀疑注入进子文档；
3. `grep -a "__dsh_desktop_chrome__" dsh-eac-shell.exe` 命中 2 次 → 确认脚本内嵌、document-start 注入；
4. 定位 `bridge.js:1536 injectChrome()`，确认守卫仅为 `getElementById`、无 `window.top` 判断；
5. 定位 `bridge.js:1613` 的 beat IIFE，确认 `src:'main'` 硬编码、无 frame 判断；
6. 无头 Chromium 同宽复刻渲染，排除宿主页面溢出/裁切；
7. 皮肤包解包确认 `top-sidebar/styles.css:4-7` 的 `fixed / inset:0 0 auto / z-index:2147483000 / height:36px`。
