# -*- coding: utf-8 -*-
"""测试腾讯接口变体 + 新浪 K 线备用源"""
import json, ssl, urllib.request, time

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120',
      'Referer': 'https://gu.qq.com/'}

CANDIDATES = [
    ('https', 'web.ifzq.gtimg.cn', 'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh510300,day,2026-11-01,2026-11-14,640,'),
    ('http',  'web.ifzq.gtimg.cn', 'http://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh510300,day,2026-11-01,2026-11-14,640,'),
    ('https', 'ifzq.gtimg.cn',     'https://ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh510300,day,2026-11-01,2026-11-14,640,'),
    ('https', 'proxy.finance.qq.com', 'https://proxy.finance.qq.com/ifzqgtimg/appstock/app/fqkline/get?param=sh510300,day,2026-11-01,2026-11-14,640,'),
    ('sina',  'money.finance.sina.com.cn', 'https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol=sh510300&scale=240&ma=no&datalen=30'),
]

if __name__ == '__main__':
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    for tag, host, url in CANDIDATES:
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
                raw = r.read()
            txt = raw.decode('utf-8', errors='replace')
            print(f"[{tag}] {host}: OK len={len(raw)} head={txt[:150]}")
        except Exception as e:
            print(f"[{tag}] {host}: FAIL {type(e).__name__}: {str(e)[:100]}")
        time.sleep(1)
