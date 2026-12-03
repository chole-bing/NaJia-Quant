# 16 · 总览屏「今日」—— 美术 Agent 执行指令

> **给谁**：美术 / 页面 Agent（只做视觉与前端骨架，不碰后端）
> **前置状态（2026-11-17 21:15，已就绪）**：端口已预留、接口已冻结、服务已在跑。
> 你现在打开就能看到真实响应，**不用等任何人**。
> **本文档可整段复制执行。**

---

## 0 一句话交代

页面你先做，数据我后面接。**接口形状已经定死并上线了**，你按它画就行：
数据没到时显示「待接入 + 原因」，数据到了同一套 DOM 自动变成真数字——
所以你的页面**不需要为"以后有数据"再改一遍**。

分工边界：

| 谁 | 做什么 | 文件 |
|---|---|---|
| **你** | 布局 + 三态视觉 + 分块降级 | `ui/static/pages/overview.html`（就地改）、必要时 `ui/static/ui_common.css`（只追加） |
| 我 / dsh | 把 `pending` 换成真实盈亏、策略数、市场宽度 | `ui/api/overview_today.py`、`ui/api/*` |

**你不许碰**：`ui/server.py`、`ui/presenter.py`、`ui/api/*`、`ui/static/tokens.css`（令牌值）。
碰了就是越界交付，会被打回。

---

## 1 你现在手上有三样工具

### 1.1 服务（已在跑，别重启）

```
http://127.0.0.1:8877/            ← 总览屏
http://127.0.0.1:8877/api/overview ← 接口
```

⚠ **端口坑**：纳佳在 **8877**。8787 是另一个旧项目，插件 `client.js` 里写死的是 8787，别搞混。
八个路由全部已验 200：`/ /a /b /c /d /e /help /params`（2026-11-17 21:15 实测）。

### 1.2 三种态，一个 URL 参数就能切

| 态 | 怎么进 | 你会看到 |
|---|---|---|
| **待接入**（默认） | `/api/overview` | `today.status="pending"`，所有数值为 `null`，每块带 `reason` |
| **有数据**（调视觉用） | `/api/overview?demo=1` | `today.status="demo"`，数值 = 2026-11-16 实测真值 |
| **失败** | `/api/overview?__fail=500` | HTTP 500，验证失败态 |

这三个态**必须都画**，缺一个不算交付。理由：真数据接上后是第三种情况（部分成功部分失败），
只画"有数据"的页面，上线当天必然崩。

### 1.3 接口已经把"格式化"做完了

你不用自己算百分比、不用自己拼千分位、不用自己加千分位逗号。
接口对每个数值都给了 `*_disp` 字符串，**你只渲染 `*_disp`**。

真实响应（`?demo=1`，2026-11-17 实跑截取）：

```
pnl.sim.amount        = -250.4          pnl.sim.amount_disp      = "-250.40 元"
pnl.sim.pct           = -0.002458       pnl.sim.pct_disp         = "-0.25%"
pnl.sim.equity        = 101637.2        pnl.sim.equity_disp      = "101,637.20 元"
pnl.sim.cum_amount_disp = "+1,637.20 元"   ← 正数带 + 号，已处理
pnl.sim.tone          = "num-down"       ← 直接用这个类名上色，别自己判正负
strategy.sim.total_disp = "6"
strategy.sim.dist_text  = "健康 1 · 观察 1 · 降级 1 · 已破 1 · 预热 2"
strategy.sim.exposure_disp = "2.25%"
market.breadth.up_disp  = "1,136"    market.breadth.up_ratio_disp = "20.27%"
market.breadth.zhaban_ratio_disp = "46.88%"
market.f_factors.summary = "3/16 有效"
```

---

## 2 冻结契约（字段名逐字照抄，不许改名、不许自己造）

完整结构（`pending` 时数值全 `null`，`demo`/`ok` 时有值，**形状完全一样**）：

```
today
├─ status          "pending" | "demo" | "ok"
├─ source          "shell" | "demo" | "real"
├─ is_demo         bool          ← true 时页面必须显著标注「演示数据」
├─ as_of           "2026-11-16" | null   ← 账本日期，不是"今天"
├─ is_today        bool | null   ← as_of 是否等于今天
├─ pnl
│  ├─ status / reason
│  ├─ note         "按最后成交价估值（mark_to_last），非收盘价；无成交日不建净值点"
│  ├─ sim / live   各含：
│  │   ├─ amount, pct, equity, init_capital, cum_amount, cum_pct, fee
│  │   ├─ valuation "mark_to_last"
│  │   ├─ as_of, trading_days, stale_days
│  │   └─ amount_disp, pct_disp, equity_disp, cum_amount_disp,
│  │      cum_pct_disp, fee_disp, tone
├─ strategy
│  ├─ status / reason
│  ├─ sim / live   各含：
│  │   ├─ total, by_verdict{healthy,watch,degraded,broken,warmup}
│  │   ├─ exposure, mdd, as_of
│  │   └─ total_disp, dist_text, exposure_disp, mdd_disp
│  └─ attention[]{ strategy_id, account, verdict, reasons[], verdict_label }
├─ market
│  ├─ status / reason / as_of
│  ├─ breadth{ up,down,flat,total,limit_up,zhaban,
│  │           up_ratio,zhaban_ratio,
│  │           *_disp ×6, up_ratio_disp, zhaban_ratio_disp }
│  ├─ f_factors{ covered, universe, items[]{key,value}, covered_disp, universe_disp, summary }
│  ├─ f_total, f_raw, f_dry_run, f_total_disp, f_raw_disp
│  └─ degraded[]   ← 13 个没数据的因子名
├─ events{ status, reason, items[], not_for_escore:true }
└─ flow  { status, reason, items[], not_for_escore:false }
```

`/api/overview` 的九个老字段（`headline / mode / as_of / snapshot_id / cards / market / pipeline / alerts / alert_count`）
**一个都不许删、不许改名**。你只许在页面上重新安排它们的位置。

---

## 3 五块的顺序（已裁定，不要调换）

打开页面第一视口，从上到下：

```
① page-head      crumb + 「总览」+ 一句话 headline + 右侧 as_of · 快照 · 数据源
② 四张 KPI 卡    [今日盈亏·模拟] [今日盈亏·实盘] [策略健康] [待你动手]
③ 两栏拆分       左侧 3/5「今日事件」   右侧 2/5「市场环境」
④ 全宽           「资金流向」
⑤ 七屏流转状态   5 个格子 + 每格「进入 X 屏」
⑥ footer         「本屏只读」说明 + 数据来源标记
```

为什么是这个顺序：前两块决定「要不要动手」（盈亏 + 策略），后三块决定「为什么」（事件 + 环境 + 资金）。
七屏流转是导航，下移到首屏之下——**但不许删**（红线）。

**第一视口预算**：1440×900 下，②③④ 必须全部落在首屏内，不滚动。
`@media (max-width: 640px)` 塌成单列，①②③④⑤ 顺序不变。

---

## 4 三态视觉规范（这是本次的重点，别只画"有数据"）

### 4.1 「待接入」态 —— 不许写「暂无数据」

`today.status === "pending"` 时：

- 数值位置显示 **`—`（长破折号）**，不是 `0`、不是 `0.00`、不是空。
  理由：写 `0` 会被读成"今天不赚不亏"，事实是"还没接数据"。
- 每块底部一行小字：`reason` 原文（接口已经把原因写成人话了，直接渲染，不要改写）
- 整块**不许**留大片空白，也不许用灰色骨架块蒙住 —— 要让人一眼看懂"这里以后有东西，现在为什么没有"

参考文案（接口 `reason` 原文，逐字用）：

| 块 | reason |
|---|---|
| 盈亏 | 端口已预留，真数据未接。账本 e/e.db 有 220 笔成交、可复算；正式实现（15 号 P0-2）接上后此处显示真实盈亏 |
| 策略 | 端口已预留，真数据未接。e/out/health_report{,_live}.json 判级齐全；正式实现接上后此处显示 6/2 个策略的健康分布 |
| 市场 | 端口已预留，真数据未接。d/out/breadth_daily.parquet 与 f_daily.parquet 覆盖到 2026-11-16；正式实现接上后此处显示涨跌家数与 3/16 有效因子 |
| 事件 | 事件层当前只吃人工填报 d/events/manual.csv，表内 0 条；财联社/华尔街见闻等抓取源可达，但入库管道尚未建立 |
| 资金 | 北向资金（262 点/日）与龙虎榜源可达，但未落盘；F_north 与 F_margin 因子库内有效值 0 条 |

### 4.2 「演示数据」态 —— 必须刺眼地标出来

`is_demo === true` 时，页面**顶部**要有不可忽视的标记，例如一条横幅：
`演示数据 · 取自 2026-11-16 账本复算 · 非今日真实盈亏`
用 `--sem-warn`（琥珀）。这行字**不许**省、不许调淡到看不见。
理由：`-250.40 元` 长得太像真的；用户哪天截图发给别人，得能一眼看出这是演示。

### 4.3 「失败」态 —— 分块降级，不许整屏清空

现在 `overview.html` 里的 `failAll()` 会把四块一起清空。**必须拆掉**：
每块独立 `try/catch`，一块失败只在该块显示「<块名> 读取失败 + 重试」，其他块照常渲染。

自证方法：`/api/overview?__fail=500` 让整屏失败；再单独构造某块 `status` 异常验证局部降级。
（服务端已提供 `?__fail=500` 注入钩子，`ui/server.py:341`）

### 4.4 日期必须与数字同源

`as_of = "2026-11-16"` 而今天是 11-17。所以标题**不许**写「今日盈亏」，写：

- `今日盈亏`（当 `is_today === true` 且 `as_of` 就是今天）
- `11-16 盈亏`＋副行`今日无成交`（当 `is_today === false`）
- `今日盈亏`＋副行`待接入`（当 `status === "pending"`）

**禁止**：标题写"今日"、数字来自 11-16。这是本次验收的一票否决项。

### 4.5 两套配色不许混

| 用途 | 用色 |
|---|---|
| 行情 / 盈亏数字 | 红涨绿跌，A 股惯例 → `num-up` / `num-down` / `num-flat`（接口已给 `tone`） |
| 风险 / 策略健康 | 三级安全色：`--acc3`(建议) / `--sem-warn`(固定) / `--sem-danger`(危险) |

不要把"策略已破"涂成绿色（那是行情色），也不要把"今日盈利"涂成琥珀（那是风险色）。

---

## 5 保命红线（违反任一条视为未交付）

1. 不许删或改名 `/api/overview` 九个老字段，也不许删页面对它们的渲染
2. 不许删「七屏流转状态」的 5 个格子与「进入 X 屏」链接，只许下移
3. 不许在数值位置写 `0` / `0.00` / 「暂无数据」冒充待接入状态
4. 不许把 `/api/overview?demo=1` 的数字当真实数据展示而不打演示标记
5. 不许改 `tokens.css` 里既有令牌的**值**；新令牌只能追加且必须带 fallback
6. 不许在 CSS 里写裸色值（必须 `var(--t1)` 一类），否则 `_check_tokens.py` 会红
7. 不许引入任何第三方 JS / CSS / 字体 CDN
8. 不许新增第 8 个导航项（导航条固定 7 项；「P 参数台」在右上角工具区）
9. 不许碰 `ui/server.py`、`ui/presenter.py`、`ui/api/*`
10. 不许在页面上硬编码任何业务数字（写死 `-250.40` 之类）—— 必须从接口取

---

## 6 自检（交付前逐条跑，把输出贴回来）

```bash
# 1) 八条路由都 200
for p in / /a /b /c /d /e /help /params; do
  echo -n "$p -> "; curl --globoff -s -o /dev/null -w "%{http_code}\n" "http://127.0.0.1:8877$p"
done

# 2) today 契约在（默认 pending 态）
curl --globoff -s "http://127.0.0.1:8877/api/overview" | python -c "import json,sys;t=json.load(sys.stdin)['data']['today'];print(t['status'],t['source'])"

# 3) 九字段一个没丢
curl --globoff -s "http://127.0.0.1:8877/api/overview" | python -c "
import json,sys;d=json.load(sys.stdin)['data']
need=['headline','mode','as_of','snapshot_id','cards','market','pipeline','alerts','alert_count']
print('缺:',[k for k in need if k not in d] or '无')"

# 4) 页面不许出现这些词
grep -n "暂无数据\|今日盈亏" ui/static/pages/overview.html || echo "OK：无禁词"
grep -n "按最后成交价估值" ui/static/pages/overview.html || echo "!! 缺估值口径说明"
grep -n "市场环境" ui/static/pages/overview.html || echo "!! 缺「市场环境」标题"
```

另外：

```bash
# 5) 机器判据（K12 是页面文案项，你的活）
cd quant && ./.venv/Scripts/python.exe "ui/_设计交接包-2026-11-17/_check_today.py" --url http://127.0.0.1:8877
# 期望：K01、K11、K12、K10 通过；K02–K09 因 pending 态而为 FAIL —— 这是正常的，
# 那几项等真数据接上才有意义。但 K12 必须 PASS。
```

---

## 7 交付物

1. 改好的 `ui/static/pages/overview.html`（就地改）
2. 三张截图（1440 宽，各一张）：
   - `?`（待接入态）
   - `?demo=1`（演示态，必须有横幅）
   - `?__fail=500`（失败态，分块降级生效）
3. 一张 640px 宽的窄屏截图（塌成单列）
4. 上面 5 条自检命令的真实输出
5. 做不到的项**如实写**，不许用近似实现蒙过去

---

## 8 已知会变的东西（提前知道，别把判断写死）

真数据接上后，这些字段会从 `null` 变成数字，**DOM 结构一个都不用改**：

| 字段 | pending | 接真数据后 |
|---|---|---|
| `pnl.{sim,live}.amount` | `null` | `-250.40`（示例值，会随账本变） |
| `strategy.{sim,live}.total` | `null` | `6` / `2` |
| `market.breadth.up` | `null` | `1136` |
| `events.status` | `"pending"` | 仍是 `"pending"` 直到事件管道建好 |
| `flow.status` | `"pending"` | 同上 |

所以前端**只许判 `status`，不许判"数值是不是 null 猜有没有数据"**。
两种写法看起来一样，但后者在"某天真的盈亏为 0"时会误判成"没数据"。

---

## 9 回滚点

改坏了就拷回来，这是唯一一份干净的原稿：

```
ui/_设计交接包-2026-11-17/基线/overview-当前-190行-2026-11-17.html
  → 复制覆盖 ui/static/pages/overview.html
```

（项目不是 git 仓库，没有 `git checkout` 可救，所以留了实体副本。）

---

**变更记录**

| 时间 | 内容 |
|---|---|
| 2026-11-17 21:16 | 首版。接口端口壳已上线（`today-shell/0.1.0`），`?demo=1` 已验证 K02–K11 全过；本文只交页面，不交数据 |
