# 第 28 轮 · 开发日报（dev28a · sweep）· 含 12 条裁定执行

> 01:07:03 进轮 → 01:24 交付。**18 条：15 closed / 3 partial / 0 deferred**；`ruling_28` 的 12 条 `choose` 全部按 `options[].key` 逐字执行。

## 一、逐条结果

| ID | 结果 | 做了什么 | 控制组（改前 → 改后） |
|---|---|---|---|
| R28-01 | closed | 12 个 C 包 gates **10 键 → 8 键**（G1–G8，G2=RETIRED）；`c/build.py` 写入侧同步改，Q11/Q12 挪到 `gate_extra` | `c.build --check`：FAIL `pass=13 fail=1` → **PASS `pass=14 fail=0`**（12 包全跑） |
| R28-02 | closed | 6 个 official 包全降 draft（契约里查不到 F1–F5 覆盖清单，取安全侧） | official 6 → **0** |
| R28-03 | closed | pages/ 去掉第三参硬编码色 | `#RRGGBB` 1+1 → **0+0** |
| R28-04 | closed | overview 唯一 button 改成 `<a>` + preventDefault | 控件数 **1 → 0** |
| R28-06 | closed | `scripts/loop_mark.py`（start/ok/err 钩子，时间取真钟，无 `--at` 参数）+ 配对守卫 | 守卫不通过 1 轮 → **0 轮**；round27 按真实时间登记 `gap_detected` |
| R28-07 | closed | `health_report.date` 走 `sync_mirror` 取 `max(trade_date)` | 2026-11-16 → **2026-11-19** |
| R28-08 | closed | 只读自检 `scripts/check_bars_cutoff.py` | research 越界 0 行；越界副本喂 loader **必抛 BarsConfigError** |
| R28-10 | closed | P20261126-C-0001 降 draft（assumed 仍 PENDING，**不代签**） | C13：FAIL → **PASS** |
| R28-11 | closed | 攻坚清单 218×2 → 37×2 | `grep 218` 2 → **0**；实跑 place=37 / trades=235 |
| R28-12 | closed | 血缘侧栏决策出处可点（ref 直显 + `/api/params/audit?param=`） | 契约缺口曾 1（我写错路由）→ **0** |
| R28-13 | closed | 报告正文只留当日分母，342/343 移到文末附录 | 正文旧分母 **11 行 → 0 行**，附录 3 行 |
| R28-14 | closed（与 dev28b 合并，owner=dev28b） | 三页账加运行时前置：dsh 探不通 → 判「未执行」并单列 | 9/9/9 清单仍相等，但出现「未执行 1 项」，不再被读成绿；EXIT 保持 0 |
| R28-15 | closed | R3-04 class→needs_boss；policy 写 underload 豁免 | executable 1 → **0** |
| R28-16 | closed | 特殊档卡面渲染「改了会怎样」（取 `param_docs.final_effect`） | 0 处 → 覆盖 **14 个**参数（特殊档 18 个 hard） |
| R28-17 | closed（与 dev28b 合并，owner=dev28b） | 看板加「动作真接线」（accept.endpoints_selftest 8/8） | 注入 1 红即判红、0 用例判未执行；b/package failed 原样打印不隐藏 |
| R27-01 | **partial 85%** | 无包时自动 translate→promote 一条链（`scripts/b_upgrade.py`） | `ActionError(NO_PKG)` → **可执行 argv**，跑完打印 X3/X9 终态 |
| R28-05 | **partial 70%** | 空态徽标：`UI.emptyHtml` 统一输出「真实/占位」+ 截止日/补齐命令 | 徽标 0 → 覆盖 4 个组件化块；内联骨架文案仍未带 |
| R28-09 | **partial 30%** | 浮层不可用已接进验收硬失败；顶栏独立横幅未加 | 状态由「页面看不到」→ **看板红条可见** |

## 二、三条 partial 卡在哪（命令级）

1. **R27-01（85%）**：链条已通，但「13 动作全 success」仍不成立——`b/packages` 里 0 个包，两个工作项都是终态：`1d3da57179f7=X3`（对拍一致率 **0.992** 未达阈值）、`9260a991b8e4=X9`（指标类公式超出 B 边界）。组包只在 `b/batch.py:1144` 的 S6→S7 发生。**下一轮第一条命令**：`retry` 后跑 `b.batch run --from S3 --to S7`（kh.lock 实测空闲，但占 900s 独占）。
2. **R28-05（70%）**：徽标机制落在 `UI.emptyHtml`，overview 里 4 个空态块已带；页面骨架里 12 行内联默认文案（`ov-mode` / `ov-asof` / `ov-src-tag` 一类）还是裸「暂无」。**数量口径已校准**：按看板 `EMPTY_WORDS` 五词口径 = 暂无 14 + 待接入 3 + 未生成 2 = **19 次**
   - 验徽标别 grep `overview.html`：`占位` 在那里是 **0 次**（徽标由 `nav_common.js::emptyHtml` 运行时渲染），而「真实」的 5 次命中里有 3 次是本轮之前就存在的旧文案（`真实产物`×2、`演示数据`×1），不是徽标。，与 `verify_board` 的 overview `empty_hits=19` 一致——**issue 原来写的 19 是对的**；我先只 grep 两个词得出 16/17，是漏了「未生成」2 处，已更正。
3. **R28-09（30%）**：把「浮层不可用」接进 `verify_board` 硬失败了（用户至少看见红条），但裁定要的**顶栏横幅**需要只读状态端点 + 页面渲染，两步都没做。没按 B 去拉 `eac-cli.js`。

## 三、两条要你知道的判断

1. **B1 与 B5 在同一文件上互斥**：B1 要 `gates` 恰好 8 键，B5 要 `gates.Q11` 存两次 sha256。我按裁定 A 把 Q11 挪到顶层 `gate_extra`（sha 没丢），代价是 B5 从 PASS 降为 WARN。**这是契约冲突，须会签决定 Q11 归属**；我没改 `accept/check.py` 的判据。
2. **看板 EXIT=0，但「未执行 1 项」单列**：我和 dev28b 在同一时刻改了 `verify_board.py`（我 8b/8c 直接进硬失败、他 3c-2/7b 另有同语义实现），撞车后由他合并：判「未执行」只落一次、动作组只登记不判红。现况 01:26 实跑 **EXIT=0**，页面 9/9、接口 25/25、契约缺口 0、POST 错位 0、截图 9/9、`node --check` 两页 rc=0，同时屏幕上明确打出「未执行 1 项：插件三页账 status 探不通」。撞车是我的问题，合并版胜出，我不回写。

## 四、我替你做的决定

本轮 12 条都有 `ruling`，没有自决 L2。自决只在 L1 细节：
- R28-02 取「全降 draft」而非逐包判定——契约里没有 F1–F5 覆盖清单（grep 0 命中），逐个猜比全降更危险。
- R28-10 不代签 assumed 核对——签名是人的动作，机器签等于伪造见证。
- R28-06 不回填 round27 历史时间戳，改用真实时间登记 `gap_detected`（铁律 9）。

## 五、环境与边界

临时文件只写 `E:\_NAJIA_TMP`，日志 `quant/logs/loop/R28-*.log`。未碰 `_loop_gate.py` 判据、`accept/check.py`、`quant/data/_test/`、券商与金额参数、四份协议文件；`ruling_28.json` 未动（`executed` 由驱动回写）。

## 六、闭环闸门实跑（`accept/_loop_gate.py --round 28`）

**PASS=16 / WARN=1 / FAIL=2**，两条 FAIL 都不在本轮代码上：

| G11 | FAIL | `R28-12` 在 issues_28 里被标 `closed_by_dev`，但前轮没有同 id 记录——它其实是上一轮 `R15-12` 的同一条（审核方备注原文就这么写），换了号导致史证追不到。**证据已在本轮补齐**（evidence 的 R28-12 条），但改不了审核方给的 status |
| G18 | FAIL | 主表红条 `MOD-UI3/MOD-UI8` 与 `R23-07` 换号，旧条 R23-07 仍 open。R28-03/R28-04 实际已修好（带控制组），需要审核方把 R23-07 关掉或让 accept_item 指回它 |
| G08 | WARN | 无 `recheck_28.json`（复核方产物，不是开发方的） |

这两条只能由审核方收口（我没改 `issues_28.json` 的 status）。另：G05 一开始红，是我的 `decision_request` 用了 `items[]`（闸门按 `requests[].id` 取），已改结构并把 R27-01 的键恢复成 ruling 里的 `A_auto_chain`，现 PASS。

## 七、把最后一条红也清了（顺带解开「379 vs 387」）

全量自检 `_selftest_all`：**改前 377/379（2 组红）→ 现在 387/387 全部通过（EXIT=0）**。

- `UI 端点接线` 红是因为 `b/package` 无包时抛 `NO_PKG`；R27-01 的自动链让它不再抛，转为绿。
- `E 指令表契约（M3）` 组红**不是断言失败**，是夹具过期：`e/m3_selftest.py` 里把 `build_reason_trace` 打成 `lambda row, phash=None`，而 `run_daily._write_traces` 现在会多传 `operator=` → `TypeError`，整组变 ERROR/NOTRUN。把桩签名改成 `**kw` 后 9/9 通过，**断言一条没动**。
- **顺带解释了分母之谜**：M3 组没跑起来时只记 1 条 NOTRUN，真跑是 8 条子检查 → 379 + 8 − 1 = 386，加上本轮新增的 1 条 = 387。（「387 掉到 379」不是有人删条目，是这组一直没跑。）
