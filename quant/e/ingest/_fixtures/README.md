# E 模块夹具（`Ingest` 三通道自测数据）

文件名里的 `YYYYMMDD` 是**信号日**（D 出单那天），成交落在下一个交易日。

| 文件 | 通道 | 内容 | 用途 |
|---|---|---|---|
| `orders_20261110.csv` … `orders_20261113.csv` | paper（驱动） | D 的合约表：date/strategy_id/symbol/side/qty/decision/reason/s0/s_final/top_layer/events/f_factors | 模拟成交 + 复盘第 2 节的 S₀→S_final 推导 |
| `broker_20261111.csv` | csv_export（校验） | 券商交割单：中文表头 + 合计行 + 撤单行 | 验证列名映射、合计/撤单剔除、与 paper 对账 |
| `ocr_20261111.txt` | ocr_screenshot（审计） | 截图 OCR 旁路文本（本机无 OCR 引擎） | 验证「只入账、永不驱动干预」 |

## 去重预期（账户 sim）
- 入账：paper 11 / csv 3 / ocr 3
- 去重后 kept = 13（paper 11 + csv 独有 1 + ocr 独有 1），shadowed = 4
- **OCR 永远不能覆盖 paper / csv**（同一天同一笔以 paper 为准）

## 为什么价格是 2026 年的真实量级
成交价来自通达信本地盘后包（`E:\tongdaxinglianghuaban\vipdoc`）的**次一交易日开盘价 + 1 tick**，
例如 sh510500 2026-11-11 开盘 6.664 → paper 成交 6.665。
csv 里的 6.670 / 4.130 是「真实成交价」，与 paper 的差就是滑点假设误差——差异本身是 E 要暴露的信号。

> 这些是**自测夹具**，不是真实成交流水；真实运行时若 `quant/d/out/orders_*.csv` 存在，
> 优先级高于本目录（见 `paper.discover_orders()`）。
