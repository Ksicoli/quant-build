# -*- coding: utf-8 -*-
import re, json, requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0", "Referer": "https://finance.sina.com.cn/"}
def sina_kline(sym):
    url = f"https://stock.finance.sina.com.cn/usstock/api/jsonp_v2.php/var%20_{sym}=/US_MinKService.getDailyK?symbol={sym}&___qn=3"
    r = requests.get(url, headers=UA, timeout=15)
    txt = r.text
    m = re.search(r"\((\[.*\])\)", txt, re.S)
    if not m:
        print(f"{sym}: no match, head={txt[:150]!r}")
        return None
    return json.loads(m.group(1))

for sym in ["roiv", "cdro", "dvn"]:
    try:
        j = sina_kline(sym)
        if j:
            print(f"--- {sym}: {len(j)} bars ---")
            for bar in j[:4] + j[-3:]:
                print("   ", bar)
    except Exception as e:
        print(sym, "ERR", e)
