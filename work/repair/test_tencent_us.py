# -*- coding: utf-8 -*-
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
for url in [
  "https://web.ifzq.gtimg.cn/appstock/app/usfqkline/get?param=usROIV,day,2021-09-20,2021-11-05,120,qfq",
  "https://web.ifzq.gtimg.cn/appstock/app/kline/kline?param=usROIV,day,2021-09-20,2021-11-05,120",
  "https://web.ifzq.gtimg.cn/appstock/app/day/query?code=usROIV",
]:
    try:
        r = requests.get(url, headers=UA, timeout=12)
        print("URL:", url[:100])
        print("  HTTP", r.status_code, "len", len(r.text), "| head:", r.text[:220].replace("\n"," "))
    except Exception as e:
        print("ERR", e)
