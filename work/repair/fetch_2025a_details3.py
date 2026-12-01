# -*- coding: utf-8 -*-
import re, json, requests

UA = {"User-Agent": "FinTechGroup-ECON1501 student@example.com"}
UA_S = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0", "Referer": "https://finance.sina.com.cn/"}
def get(url, tries=3):
    import time
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=25)
            if r.status_code == 200:
                return r
        except Exception:
            pass
        time.sleep(2.5)
    return None
def clean(t):
    t = re.sub(r"<[^>]+>", " ", t)
    for a, b in [("&#160;"," "),("&nbsp;"," "),("&#8220;",'"'),("&#8221;",'"'),("&#8217;","'"),("&#8211;","-"),("&amp;","&")]:
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t)

# ENFN 精确 Final Parent Stock Price
t = clean(get("https://www.sec.gov/Archives/edgar/data/1868912/000110465925036869/tm2512751d1_8k.htm").text)
for m in list(re.finditer(r"Final Parent Stock Price as of April 16[^.]{0,120}\.", t, re.I))[:3]:
    print("ENFN:", m.group(0).strip()[:260])
for m in list(re.finditer(r"Exchange Ratio[^.]{0,200}was[^.]{0,200}\.", t, re.I))[:4]:
    s = m.group(0).strip()
    if any(c.isdigit() for c in s):
        print("ENFN ratio:", s[:300])

# JWN 特别股息金额
t2 = clean(get("https://www.sec.gov/Archives/edgar/data/72333/000110465925050982/tm2515470d12_8k.htm").text)
for m in list(re.finditer(r"[^.]{0,120}Special Dividend Amount[^.]{0,120}\.", t2, re.I))[:3]:
    print("JWN:", m.group(0).strip()[:260])

# AGS $12.50 引文（2024-08-07 代理 8-K）
t3 = clean(get("https://www.sec.gov/Archives/edgar/data/1593548/000119312524195875/d875532d8k.htm").text)
for m in list(re.finditer(r"[^.]{0,200}\$12\.50[^.]{0,200}\.", t3, re.I))[:3]:
    print("AGS:", m.group(0).strip()[:280])

# AMCR 新浪 5 月收盘
url = "https://stock.finance.sina.com.cn/usstock/api/jsonp_v2.php/var%20_amcr=/US_MinKService.getDailyK?symbol=amcr&___qn=3"
r = requests.get(url, headers=UA_S, timeout=20)
m = re.search(r"\((\[.*\])\)", r.text, re.S)
bars = json.loads(m.group(1))
closes = {b["d"]: float(b["c"]) for b in bars}
for d in ["2025-04-30", "2025-05-01", "2025-05-02", "2025-05-30"]:
    print("AMCR", d, "->", closes.get(d))
may_days = [d for d in closes if "2025-05" in d]
print("AMCR 5月天数:", len(may_days), "| 月末:", closes[may_days[-1]] if may_days else None)
