# -*- coding: utf-8 -*-
"""探查 baostock 清单与 cnfunds CSV，确认可行后进入 P1.1"""
import sys, datetime, urllib.request, ssl, os

def probe_baostock():
    import baostock as bs
    print("== login ==")
    lg = bs.login()
    print("login:", lg.error_code, lg.error_msg)
    try:
        # 用今天；若空则往前找交易日
        for back in range(0, 6):
            d = (datetime.date.today() - datetime.timedelta(days=back)).strftime("%Y-%m-%d")
            rs = bs.query_all_stock(day=d)
            rows = []
            while rs.next():
                rows.append(rs.get_row_data())
            print(f"query_all_stock({d}) -> {len(rows)} rows, fields={rs.fields if hasattr(rs,'fields') else '?'}")
            if rows:
                print("  样例:", rows[:2])
                # 统计 ETF 前缀
                etf = [r for r in rows if r[0].split('.')[-1][:2] in ('51','15','56','58')]
                print(f"  51/15/56/58 开头: {len(etf)} 只")
                # 看看 code 格式
                print("  code 格式样例:", [r[0] for r in rows[:3]], "名称:", [r[-1] for r in rows[:3]])
                break
    finally:
        bs.logout()

def probe_cnfunds():
    url = "https://raw.githubusercontent.com/fxyz999/cnfunds/master/all_cn_funds_book.csv"
    ctx = ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
    req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
        raw = r.read()
    print(f"\ncnfunds CSV {len(raw)} bytes")
    import io
    text = raw.decode('utf-8-sig', errors='replace')
    lines = text.splitlines()
    print("行数:", len(lines), "表头:", lines[0][:300])
    print("样例行:", lines[1][:300] if len(lines)>1 else "")
    # 检查 510300
    for ln in lines[1:6]:
        print("  ", ln[:160])

if __name__ == "__main__":
    print("Python", sys.version)
    probe_baostock()
    probe_cnfunds()
