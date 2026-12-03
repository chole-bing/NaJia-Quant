# -*- coding: utf-8 -*-
"""调试中证官网分页"""
import json, ssl, urllib.request

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120',
      'Content-Type': 'application/json', 'Referer': 'https://www.csindex.com.cn/'}
URL = 'https://www.csindex.com.cn/csindex-home/index-list/query-index-item'


def call(page, size=100):
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    body = json.dumps({
        "sorter": {"sortField": None, "sortOrder": None},
        "pager": {"pageNum": page, "pageSize": size},
        "indexFilter": {"ifCustomized": None, "ifTracked": None, "ifWeightCapped": None,
                        "indexCompliance": None, "hotSpot": None, "indexClassify": None,
                        "currency": None, "region": None, "indexSeries": None},
    }).encode()
    req = urllib.request.Request(URL, data=body, headers=UA, method='POST')
    with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
        return json.loads(r.read().decode())


if __name__ == '__main__':
    for page in [1, 2, 3]:
        try:
            j = call(page)
            print(f"page={page} keys={list(j.keys())} total={j.get('total')} currentPage={j.get('currentPage')} pageSize={j.get('pageSize')} data_type={type(j.get('data')).__name__} n={len(j.get('data') or [])}")
            d = j.get('data')
            if isinstance(d, list) and d:
                print("   first indexCode:", d[0].get('indexCode'), d[0].get('indexName'))
        except Exception as e:
            print(f"page={page} FAIL {type(e).__name__}: {e}")
    # 试 pageSize 大
    try:
        j = call(1, 5000)
        d = j.get('data') or []
        print(f"pageSize=5000 -> n={len(d)}")
    except Exception as e:
        print("pageSize=5000 FAIL:", type(e).__name__, e)
