# -*- coding: utf-8 -*-
"""测试腾讯接口（与 P1.4 相同方式）"""
import json, ssl, urllib.request, time

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120'}
URL = ('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get'
       '?param=sh510300,day,2026-11-01,2026-11-14,640,')

if __name__ == '__main__':
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    for attempt in range(3):
        try:
            req = urllib.request.Request(URL, headers=UA)
            with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
                raw = r.read()
            print(f"attempt {attempt+1}: HTTP OK len={len(raw)}")
            j = json.loads(raw.decode())
            d = j.get('data', {}).get('sh510300', {})
            rows = d.get('day') or []
            print("rows:", len(rows), "sample:", rows[-2:] if rows else None)
            break
        except Exception as e:
            print(f"attempt {attempt+1} FAIL: {type(e).__name__}: {e}")
            time.sleep(2)
