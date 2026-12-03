# 第 26 轮（第二趟）开发回执

**真闭 4 条**：R20-05、R16-03@backlog、R15-12@backlog、R1-07；另修掉上一趟发现的 D26-03（非 issues id，不计入 closed）。日志 `logs/loop/<id>.log` 尾部均有 rc=。

## 一、证据

| 条目 | 命令 | 关键输出 |
|---|---|---|
| R20-05 | `scripts/repro_r20_05.py` | 旧现金 99894.90（扣 1 笔）／新 99789.80（扣 2 笔），持仓 200 |
| R16-03@backlog | `scripts/verify_cost_params.py` | 四项 locked/不可编辑；写盘 2 次被拒且指纹不变；三项成对断言 X≠Y；d↔e 不一致 0 |
| R15-12@backlog | `scripts/check_denominators.py` | 自检 387、参数 54+12+3=69；五层展示面不一致 **0** |
| R1-07 | `scripts/check_test_isolation.py` | 白名单外越界 0；未授权读抛错；授权读留痕 |
| D26-03 | `build_execution_queue.py --write --check` | Σ类=Σ级=total=20，回读 OK |

## 二、改了什么

1. **成本四项进参数台并硬锁**：`d/config.yaml` 新增 `cost:` 段（佣金/滑点/最低佣金/本金），四项 `locked: true`；`e/config.py` 从 d 读，`e/config.yaml` 写不同值启动即报错。参数台 65→69 条，四项不可编辑，写一次拒一次。
2. **一个数一个出处**：自检分母只认 `baseline.json` 的 387；参数分母只认「54+12+3=69」。旧参数表写死的「48+12+3」是错的，改现数派生。
3. **同一天两份订单不再重复扣钱**：`paper.ingest` 只读一次账本、逐文件累加。
4. **测试集谁能读写成了文件**：`state/test_isolation_policy.json`（3 个允许脚本 + 7 处注释提及各写理由）+ 四断言脚本，越界即红。
5. **队列三个数同源**：旧文件 25/17/27 并存；加「退役清单」防已闭环条目重跑复活，三数不符不许写盘。

## 三、我替你做的决定

R20-05 一次 `load_state` 跨文件共用（`e/run_daily.py:120-125` 早已如此，属补齐）；R16-03 以 d 为权威源（任务书 + P-E §五）；R15-12@backlog 自检与参数各一个分母（量纲不同）；R1-07 清单+四断言（Q08 已裁 B+C）。

## 四、没做完 / 卡在哪

- R15-12（看板 T5 类）未动 0%。R17-03 卡在 `/api/overview` 四卡空态写法（口径裁定非 bug）。R18-09 C1 判 11 条 authorized=false，本轮自检又加 2 条已授权，口径需与 C1 一起裁。其余 R21-B01/B02、R22-B01、R3-04、R20-06、R18-02 未动。
- **队列 17→20**：重算后 5 条曾被无记录手工出队的条目回到队列（D26b-01），据实回填，需裁是否按 verify_first 重跑。

## 五、新发现

D26b-01 上一版 17 条靠手工删条目、5 条无退役记录；D26b-02 退役清单成新手维护点；D26b-03 `INIT_CAPITAL` 在 e 侧无计算点，只验到「进台+硬锁+同值」；D26b-04 看板直读 `_LOCK.json` 绕过守卫；D26b-05 覆盖层静默压过代码默认值。

环境：TEMP 全程 `E:/_NAJIA_TMP`，备份在 `quant/_bak/`；`compileall` rc=0、`params_pair_selftest` 6/6、`audit_consistency` rc=0；M6 与 `accept/report.py` 未动。
