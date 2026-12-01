# -*- coding: utf-8 -*-
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
targets = {
    "eastmoney_kline": "https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=106.WPX&fields1=f1,f2&fields2=f51,f52,f53&klt=101&fqt=1&beg=20201201&end=20210131",
    "eastmoney_quote": "https://push2.eastmoney.com/api/qt/stock/get?secid=106.WPX&fields=f43,f57,f58",
    "sina_gb": "https://hq.sinajs.cn/list=gb_wpx",
    "netease": "https://img1.money.126.net/data/hs/kline/day/history/2021/WPX.json",
    "tencent_kline": "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=usWPX,day,2020-12-01,2021-01-31,320,qfq",
}
for name, url in targets.items():
    try:
        h = dict(UA)
        if name == "sina_gb":
            h["Referer"] = "https://finance.sina.com.cn/"
        r = requests.get(url, headers=h, timeout=12)
        body = r.text[:120].replace("\n", " ")
        print(f"{name}: HTTP {r.status_code}, len={len(r.text)}, head={body!r}")
    except Exception as e:
        print(f"{name}: ERR {type(e).__name__}: {e}")
