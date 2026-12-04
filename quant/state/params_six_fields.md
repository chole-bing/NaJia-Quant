# 参数六字段抽取报告（脚本生成，勿手改）

- 生成时间：2026-12-04T09:56:21+08:00
- 参数条数：**69**（`d/param_docs.json` 的键数，不含 `_meta`）
- 生成器：`quant/scripts/build_param_six_fields.py`

## 一、六个字段各抽到多少

| 字段 | 有值 / 总数 | 来源 |
|---|---|---|
| basis（依据） | 69/69 | config.yaml 的 desc 里抽条款引用；抽不到就用 desc 本身或标 no_clause |
| range（范围） | 69/69 | 节点自带的 `range` |
| default（默认值） | 69/69 | 节点自带的 `default` |
| unit（单位） | 58/69 | 从 desc 认单位词 |
| impact（影响面） | 69/69 | 由 `kind` 派生：formula_constant/锁定 → global |
| tier（分档） | 69/69 | 由 `locked` + `kind` 派生：锁定 → hard |

## 二、basis 四档分布（这就是「挂不上主表的项」的真实去向）

| 档 | 条数 | 含义 | 下一步 |
|---|---|---|---|
| master | 11 | 语义能对上 39-参数主表某一条 | 直接写主表条目号 + 出处，可人工抽检 |
| constitution | 9 | desc 里写了条款，但主表没这一条 | 按 desc 的引用原样写成 basis |
| doc | 49 | 有说明、没有条款 | basis 就是该参数自己的 desc（真源自带说明），不假装有上游条款 |
| none | 0 | 连说明都没有 | 进「待定常数清单」，由老板定值或确认「就是随手写的」 |

## 三、幽灵条目（参数台在展示，但三个真源里都不存在）

无。

## 四、缺字段明细

### 缺 default：0 条

无

### 缺 range：0 条

无

### 缺 unit：11 条

`anomaly.z_threshold`、`anomaly.cusum_k`、`anomaly.cusum_h`、`anomaly.drift_threshold`、`data.etf_daily_path`、`io.scores_prefix`、`io.orders_prefix`、`io.alerts_prefix`、`f.F_volume.vol_drop`、`f.F_volume.vol_panic_drop`、`f.__enabled__`

## 四、没有任何上游出处的参数（0 条）

无——每条参数至少有一句 desc 说明。
