# -*- coding: utf-8 -*-
"""检查 P1.2 进度（供外部定时调用）"""
import os, sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PARTS = os.path.join(DATA, '_parts')

if __name__ == '__main__':
    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    codes = etf['code'].tolist()
    done, empty, broken, pending = 0, 0, 0, []
    for c in codes:
        p = os.path.join(PARTS, c + '.parquet')
        if os.path.exists(p):
            done += 1
        elif os.path.exists(os.path.join(PARTS, c + '.empty')):
            empty += 1
        elif os.path.exists(os.path.join(PARTS, c + '.broken')):
            broken += 1
        else:
            pending.append(c)
    print(f"total={len(codes)} done={done} empty={empty} broken={broken} pending={len(pending)}")
    if pending:
        print("next pending:", pending[:5])
