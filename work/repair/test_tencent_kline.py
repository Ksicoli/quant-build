# -*- coding: utf-8 -*-
import requests, json

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
def kline(sym, s, e, n=120):
    url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={sym},day,{s},{e},{n},qfq"
    r = requests.get(url, headers=UA, timeout=12)
    return r.json()

for sym, s, e in [("usROIV","2021-09-20","2021-11-05"), ("usCDRO","2021-11-25","2022-02-10"), ("usDVN","2021-01-01","2021-03-10")]:
    try:
        j = kline(sym, s, e)
        d = j.get("data", {}).get(sym, {})
        days = d.get("day") or d.get("qfqday") or []
        print(f"--- {sym}: {len(days)} bars ---")
        for bar in days[:8] + days[-3:]:
            print("   ", bar)
    except Exception as ex:
        print(f"--- {sym}: ERR {ex}")
