import sys, json, pathlib
sys.path.insert(0, '.')
import pandas as pd
from b import batch as B
from b.parser import funcs as F
from b.parser import tokenize as T

RD = pathlib.Path(r'C:/Users/14997/AppData/Local/khQuant/backtest_results/strategy_98cba0dd_20160920_20231229_20261120_123244')

env, dates = B._load_bars_from_kh(None)
print(f'kh 档: {len(dates)} 根 | {dates[0]} ~ {dates[-1]}')
tr = pd.read_csv(RD / 'trades.csv')
tr['date'] = tr['datetime'].astype(str).str[:10]
print(f'kh 成交: {len(tr)} 笔')

idx = pd.RangeIndex(len(dates))
# 价格对齐校验：首笔成交价 vs 当日 close
first = tr.iloc[0]
if first['date'] in dates:
    i = dates.index(first['date'])
    print(f"价格对齐: 首笔 {first['date']} 成交 {first['price']:.4f} vs 本侧 close {env['CLOSE'].iloc[i]:.4f} "
          f"(相对误差 {abs(first['price']-env['CLOSE'].iloc[i])/first['price']:.3%})")

clean = json.loads(pathlib.Path('b/work/1d3da57179f7/01_strip.json').read_text('utf-8'))['clean_text']
prog = T.parse(clean)
vals = F.evaluate(prog, env)
orig_b = pd.Series((vals['B1'].fillna(0) != 0).to_numpy(), index=idx)
orig_s = pd.Series((vals['S1'].fillna(0) != 0).to_numpy(), index=idx)

buy_days = set(tr[tr['action'] == 'buy']['date'])
sell_days = set(tr[tr['action'] == 'sell']['date'])
st_b = pd.Series([d in buy_days for d in dates], index=idx)
st_s = pd.Series([d in sell_days for d in dates], index=idx)

def stat(orig, strat, tag):
    u = orig | strat
    both = int((orig & strat).sum())
    n_o, n_s, n_u = int(orig.sum()), int(strat.sum()), int(u.sum())
    return {'tag': tag, 'orig': n_o, 'strat': n_s, 'both': both, 'union': n_u,
            'recall': round(both / n_o, 4) if n_o else None,
            'fp': round((n_s - both) / n_s, 4) if n_s else 0.0,
            'missed': sorted([d for d, o, s in zip(dates, orig, strat) if o and not s]),
            'extra': sorted([d for d, o, s in zip(dates, orig, strat) if s and not o])}

rows = [stat(orig_b, st_b, 'buy 事件vs成交'), stat(orig_s, st_s, 'sell 事件vs成交')]
for r in rows:
    print(f"\n{r['tag']}: 原 {r['orig']} / 策 {r['strat']} / 交集 {r['both']} / recall {r['recall']} / fp {r['fp']}")
    print(f"  漏 {len(r['missed'])}: {r['missed'][:8]}")
    print(f"  多 {len(r['extra'])}: {r['extra'][:8]}")

# 过持仓状态机：空仓才买、有仓才卖
def through_sm(buy_sig, sell_sig):
    pos, out_b, out_s = False, [], []
    for i in idx:
        if pos and bool(sell_sig.iloc[i]):
            out_s.append(True); pos = False
        elif not pos and bool(buy_sig.iloc[i]):
            out_b.append(True); pos = True
        else:
            out_b.append(False); out_s.append(False)
    return pd.Series(out_b, index=idx), pd.Series(out_s[:len(idx)] + [False]*(len(idx)-len(out_s)), index=idx)

fb, fs = through_sm(orig_b, orig_s)
rows2 = [stat(fb, st_b, 'buy 过状态机vs成交'), stat(fs, st_s, 'sell 过状态机vs成交')]
print('\n' + '='*60)
for r in rows2:
    print(f"\n{r['tag']}: 原 {r['orig']} / 策 {r['strat']} / 交集 {r['both']} / recall {r['recall']} / fp {r['fp']}")
    print(f"  漏 {len(r['missed'])}: {r['missed'][:8]}")
    print(f"  多 {len(r['extra'])}: {r['extra'][:8]}")
