"""P-A.4 第 1 轮假设池：20 条，每条必须有「经济逻辑一句话 + 表达式」。

为什么这些假设值得试（一句话版本）：
  ETF 轮动的公开异象主要是「短期反转 + 中期动量 + 低波动 + 量能放大」四族，
  国内 ETF 因申赎套利与做市商，量价类信号通常比基本面类更稳定。
  第一批只做这四族的单链基线，不加结构 —— 基线过不了的门，加了结构只是拟合。

表达式硬边界（dsl 已强制）：22 算子白名单 / 窗口 8 档 / depth ≤ 6 / ops ≤ 12。
"""

HYPOTHESES_ROUND_01 = [
    # ---------------- A. 短期反转（5 日）----------------
    {"expr": "rank(ts_delta(close, 5))",
     "logic": "5 日绝对涨幅高的票短期回吐，横截面反转（ETF 做市商压价）",
     "params": {"family": "reversal", "window": 5}},
    {"expr": "rank(ts_pctchange(close, 5))",
     "logic": "同族但用收益率口径（消除价格水平差异），反转信号更可比",
     "params": {"family": "reversal", "window": 5}},

    # ---------------- B. 中期动量（20 / 60 日）----------------
    {"expr": "rank(ts_delta(close, 20))",
     "logic": "20 日绝对动量：月度趋势延续，宽基 ETF 上的经典中期动量",
     "params": {"family": "momentum", "window": 20}},
    {"expr": "rank(ts_pctchange(close, 20))",
     "logic": "20 日收益率动量，剔除价格水平影响",
     "params": {"family": "momentum", "window": 20}},
    {"expr": "rank(ts_pctchange(close, 60))",
     "logic": "60 日季度动量：机构调仓周期对应的趋势延续",
     "params": {"family": "momentum", "window": 60}},
    {"expr": "ts_rank(close, 20)",
     "logic": "20 日时序排名：把动量转成 0–1，抗极端值比绝对涨幅强",
     "params": {"family": "momentum", "window": 20}},
    {"expr": "ts_rank(close, 60)",
     "logic": "60 日时序排名，季度趋势的位置度量",
     "params": {"family": "momentum", "window": 60}},

    # ---------------- C. 波动 / 尾部风险 ----------------
    {"expr": "rank(ts_std(pct_chg, 20))",
     "logic": "20 日波动率：低波动异象，波动大的票后续风险调整收益差",
     "params": {"family": "vol", "window": 20}},
    {"expr": "rank(ts_std(pct_chg, 60))",
     "logic": "60 日波动率，季度尺度上的低波动异象",
     "params": {"family": "vol", "window": 60}},
    {"expr": "rank(ts_skew(pct_chg, 20))",
     "logic": "20 日偏度：正偏（偶发大涨）的票被追高，后续回撤更大",
     "params": {"family": "vol", "window": 20}},
    {"expr": "rank(ts_kurt(pct_chg, 20))",
     "logic": "20 日峰度：厚尾票的风险未被定价，横截面上应低配",
     "params": {"family": "vol", "window": 20}},

    # ---------------- D. 位置（距高点/低点）----------------
    {"expr": "rank(ts_max(close, 60))",
     "logic": "60 日最高价：价格创新高的票动量强，横截面高位者继续走强",
     "params": {"family": "position", "window": 60}},
    {"expr": "rank(ts_min(close, 60))",
     "logic": "60 日最低价：低位票的均值回复潜力，与高点互为镜像假设",
     "params": {"family": "position", "window": 60}},

    # ---------------- E. 量能 ----------------
    {"expr": "rank(ts_mean(turn, 20))",
     "logic": "20 日平均换手：高换手代表分歧/情绪，后续收益通常偏弱",
     "params": {"family": "volume", "window": 20}},
    {"expr": "rank(ts_mean(turn, 60))",
     "logic": "60 日平均换手，季度尺度的关注度代理",
     "params": {"family": "volume", "window": 60}},
    {"expr": "rank(ts_pctchange(ts_mean(amount, 20), 20))",
     "logic": "成交额 20 日放大率：资金持续流入的票趋势更强",
     "params": {"family": "volume", "window": 20}},
    {"expr": "rank(ts_corr(close, volume, 20))",
     "logic": "20 日量价相关：量价同向（价涨量增）是健康趋势，反向是背离",
     "params": {"family": "volume", "window": 20}},
    {"expr": "zscore(ts_mean(turn, 60))",
     "logic": "60 日换手 zscore：同族但用标准差归一，横截面可比性更好",
     "params": {"family": "volume", "window": 60}},
    {"expr": "rank(ts_std(turn, 20))",
     "logic": "20 日换手波动：换手忽高忽低代表资金进出不稳，应低配",
     "params": {"family": "volume", "window": 20}},
    {"expr": "rank(ts_delta(ts_mean(amount, 20), 20))",
     "logic": "成交额动量：20 日均额相对 20 日前的绝对变化，资金趋势加速",
     "params": {"family": "volume", "window": 20}},
]


def round_01() -> list[dict]:
    return [dict(h) for h in HYPOTHESES_ROUND_01]
