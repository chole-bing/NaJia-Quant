"""P-A.4 第 6 轮：**只用前 78 条从未出现过的信息源**（high / low / open）。

依据审计 48 号 §六 的核对结果：
  · 日内结构 high/low/open —— 78 条里出现 0 次，真新 ✅ 预算主要给这里
  · ts_corr(turn, pct_chg, n) —— ts_corr 已用 20 次，唯一假设里该族 9 条、t 最高 −0.36
    → 已接近判死，本轮 **0 条**
  · 时序极值（ts_max/ts_min）族已饱和（16 条，t 跨度仅 0.055）→ 本轮 **不用** ts_max/ts_min

硬约束遵守：
  1. 每条先写「因为…所以…」，写不出因果的不进候选池
  2. 同一经济逻辑最多 3 个表达式（换窗口算同一逻辑）
  3. 一级筛选只算 IC 不回测，按 t 降序取前 20

经济逻辑分组（每组 ≤3 条）：
  A 高点动量   high 持续抬升 = 上冲有承接，ETF 里代表买盘强
  B 低点动量   low 持续抬升 = 杀跌无力，下影线上移
  C 高点波动   high 的波动 = 日内上冲幅度的不稳定度
  D 低点波动   low 的波动 = 日内下探幅度的不稳定度
  E 高点位置   argmax(high) 近端 → 新高出现在最近，趋势新鲜
  F 低点位置   argmin(low) 近端 → 新低出现在最近，趋势向下但新鲜
  G 开盘波动   open 的波动 = 隔夜跳空幅度
  H 开盘动量   open 的漂移 = 隔夜定价漂移
  I 高点平滑   decay_linear(high) 越近权重越大
  J 低点平滑   decay_linear(low)
"""

HYPOTHESES_ROUND_06 = [
    # ---- A 高点动量（≤3）----
    {"expr": "rank(ts_delta(high, 20))",
     "because": "因为 high 是日内上冲极值，20 日高点持续抬升说明每一波上冲都在创新高、有承接",
     "so": "所以高点动量大者后续更可能延续",
     "params": {"family": "日内结构-高点动量", "logic_id": "A"}},
    {"expr": "rank(ts_pctchange(high, 20))",
     "because": "同上，但用比例消除高价 ETF 与低价 ETF 的绝对差不可比问题",
     "so": "所以横截面上更可比",
     "params": {"family": "日内结构-高点动量", "logic_id": "A"}},
    {"expr": "rank(ts_delta(high, 60))",
     "because": "季度尺度的高点抬升，过滤 20 日内的短期噪声（同一逻辑的第三档窗口）",
     "so": "所以更慢但更稳",
     "params": {"family": "日内结构-高点动量", "logic_id": "A"}},

    # ---- B 低点动量（≤3）----
    {"expr": "rank(ts_delta(low, 20))",
     "because": "因为 low 是日内下探极值，20 日低点持续抬升说明杀跌一次比一次浅",
     "so": "所以低点动量大者卖压衰竭",
     "params": {"family": "日内结构-低点动量", "logic_id": "B"}},
    {"expr": "rank(ts_pctchange(low, 20))",
     "because": "同 B，改用比例口径",
     "so": "所以跨标的可比",
     "params": {"family": "日内结构-低点动量", "logic_id": "B"}},
    {"expr": "rank(ts_delta(low, 60))",
     "because": "季度尺度的低点抬升，同 B 的第三档窗口",
     "so": "所以更慢更稳",
     "params": {"family": "日内结构-低点动量", "logic_id": "B"}},

    # ---- C 高点波动（≤3）----
    {"expr": "rank(ts_std(high, 20))",
     "because": "因为 high 的波动衡量上冲幅度是否稳定，忽高忽低的上冲代表资金无纪律",
     "so": "所以上冲波动大的票后续更差",
     "params": {"family": "日内结构-高点波动", "logic_id": "C"}},
    {"expr": "rank(ts_std(high, 60))",
     "because": "季度尺度的高点波动，同 C 的第二档窗口",
     "so": "所以更稳",
     "params": {"family": "日内结构-高点波动", "logic_id": "C"}},

    # ---- D 低点波动（≤3）----
    {"expr": "rank(ts_std(low, 20))",
     "because": "因为 low 的波动衡量下探幅度是否稳定，下探深度忽大忽小代表承接不稳",
     "so": "所以下探波动大的票风险未被定价",
     "params": {"family": "日内结构-低点波动", "logic_id": "D"}},
    {"expr": "rank(ts_std(low, 60))",
     "because": "季度尺度低点波动，同 D 的第二档窗口",
     "so": "所以更稳",
     "params": {"family": "日内结构-低点波动", "logic_id": "D"}},

    # ---- E 高点位置（≤3）----
    {"expr": "rank(ts_argmax(high, 20))",
     "because": "因为 argmax(high) 给出 20 日内最高点出现在第几天，越靠近今天说明新高越新鲜",
     "so": "所以位置靠后的票趋势更新鲜",
     "params": {"family": "日内结构-高点位置", "logic_id": "E"}},
    {"expr": "rank(ts_argmax(high, 60))",
     "because": "季度尺度的高点新鲜度，同 E 的第二档窗口",
     "so": "所以更稳",
     "params": {"family": "日内结构-高点位置", "logic_id": "E"}},

    # ---- F 低点位置（≤3）----
    {"expr": "rank(ts_argmin(low, 20))",
     "because": "因为 argmin(low) 给出 20 日内最低点出现在第几天，靠后说明新低刚发生",
     "so": "所以与 E 互为镜像，可检验方向是否对称",
     "params": {"family": "日内结构-低点位置", "logic_id": "F"}},
    {"expr": "rank(ts_argmin(low, 60))",
     "because": "季度尺度低点新鲜度，同 F 的第二档窗口",
     "so": "所以更稳",
     "params": {"family": "日内结构-低点位置", "logic_id": "F"}},

    # ---- G 开盘波动（≤3）----
    {"expr": "rank(ts_std(open, 20))",
     "because": "因为 open 的波动直接衡量隔夜跳空的不稳定度，跳空大说明隔夜信息冲击强",
     "so": "所以跳空不稳定的票风险溢价被高估后回归",
     "params": {"family": "波动结构-开盘波动", "logic_id": "G"}},
    {"expr": "rank(ts_std(open, 60))",
     "because": "季度尺度隔夜跳空波动，同 G 的第二档窗口",
     "so": "所以更稳",
     "params": {"family": "波动结构-开盘波动", "logic_id": "G"}},

    # ---- H 开盘动量（≤3）----
    {"expr": "rank(ts_delta(open, 20))",
     "because": "因为 open 的漂移反映隔夜定价的系统性上移，机构常在隔夜挂单建仓",
     "so": "所以开盘价持续上移的票有隔夜资金流入",
     "params": {"family": "波动结构-开盘动量", "logic_id": "H"}},
    {"expr": "rank(ts_pctchange(open, 20))",
     "because": "同 H，用比例口径消除价格水平差",
     "so": "所以跨标的可比",
     "params": {"family": "波动结构-开盘动量", "logic_id": "H"}},

    # ---- I / J 平滑（各 1 条，新算子维度）----
    {"expr": "rank(decay_linear(high, 20))",
     "because": "因为线性衰减给最近的上冲更高权重，比等权均值更快反映当下上冲强度",
     "so": "所以它介于动量与均值之间，是 high 字段的新聚合方式",
     "params": {"family": "日内结构-高点平滑", "logic_id": "I"}},
    {"expr": "rank(decay_linear(low, 20))",
     "because": "因为低点的衰减均值同样强调最近的下探深度",
     "so": "所以与 I 互为镜像",
     "params": {"family": "日内结构-低点平滑", "logic_id": "J"}},
]


def round_06() -> list[dict]:
    return [dict(h) for h in HYPOTHESES_ROUND_06]
