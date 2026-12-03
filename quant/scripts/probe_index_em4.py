# -*- coding: utf-8 -*-
"""T3 probe 4: 东财基金档案页 jbgk 抓「跟踪标的」"""
import re, ssl, urllib.request

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120'}
URL = 'https://fundf10.eastmoney.com/jbgk_{code}.html'


def fetch(code):
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(URL.format(code=code), headers=UA)
    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        raw = r.read()
    for enc in ('utf-8', 'gbk'):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode('utf-8', errors='replace')


def extract(html):
    """提取 跟踪标的"""
    # 找 <th>跟踪标的</th><td>...</td>
    m = re.search(r'跟踪标的[^<]*</th>\s*<td[^>]*>(.*?)</td>', html, re.S)
    if m:
        return re.sub(r'<[^>]+>', '', m.group(1)).strip()
    # 备用：找包含"跟踪标的"的表格行
    m2 = re.search(r'跟踪标的(.{0,200}?)</td>', html, re.S)
    if m2:
        return re.sub(r'<[^>]+>', '', m2.group(1)).strip()
    return None


if __name__ == '__main__':
    for code in ['510300', '512480', '588000', '159915', '560010']:
        try:
            html = fetch(code)
            name = re.search(r'<title>(.*?)</title>', html, re.S)
            idx = extract(html)
            print(f"{code}: len={len(html)} name={(name.group(1).strip() if name else '?')} 跟踪标的={idx!r}")
        except Exception as e:
            print(f"{code}: FAIL {type(e).__name__}: {str(e)[:150]}")
