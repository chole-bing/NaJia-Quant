# -*- coding: utf-8 -*-
"""T3 probe: 中证指数官网完整指数列表（含 H30xxx）"""
import json, ssl, urllib.request

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120',
      'Content-Type': 'application/json', 'Referer': 'https://www.csindex.com.cn/'}


def try_csindex():
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    url = 'https://www.csindex.com.cn/csindex-home/index-list/query-index-item'
    body = json.dumps({
        "sorter": {"sortField": None, "sortOrder": None},
        "pager": {"pageNum": 1, "pageSize": 100},
        "indexFilter": {"ifCustomized": None, "ifTracked": None, "ifWeightCapped": None,
                        "indexCompliance": None, "hotSpot": None, "indexClassify": None,
                        "currency": None, "region": None, "indexSeries": None},
    }).encode()
    req = urllib.request.Request(url, data=body, headers=UA, method='POST')
    with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
        return json.loads(r.read().decode())


if __name__ == '__main__':
    try:
        j = try_csindex()
        print("keys:", list(j.keys()))
        data = j.get('data') or j.get('rows') or []
        print("rows:", len(data))
        if data:
            print("first:", json.dumps(data[0], ensure_ascii=False)[:500])
            print("fields:", list(data[0].keys()))
    except Exception as e:
        print("FAIL:", type(e).__name__, str(e)[:300])
