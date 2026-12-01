# -*- coding: utf-8 -*-
import re, json, time, requests

UA = {"User-Agent": "FinTechGroup-ECON1501 student@example.com"}
def get(url, tries=3):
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

# ENFN: 完整句
t = clean(get("https://www.sec.gov/Archives/edgar/data/1868912/000110465925036869/tm2512751d1_8k.htm").text)
i = t.find("Final Parent Stock Price as of April 16")
print("ENFN FPS 句:", t[i:i+220])
j = t.find("Exchange Ratio was")
print("ENFN ratio 句:", t[j:j+180])
k = t.find("Per Share Parent Stock Amount")
print("ENFN stock amount 句:", t[k:k+240])

# JWN 特别股息：更宽上下文
t2 = clean(get("https://www.sec.gov/Archives/edgar/data/72333/000110465925050982/tm2515470d12_8k.htm").text)
for m in list(re.finditer(r"[^.]{0,260}Special Dividend Amount[^.]{0,120}\.", t2, re.I))[:2]:
    print("JWN:", m.group(0).strip()[:380])

# AGS: DEFM14A 找 $12.50
r = get("https://data.sec.gov/submissions/CIK0001593548.json")
if r:
    j = r.json(); f = j["filings"]["recent"]
    for i in range(len(f["form"])):
        d = f["filingDate"][i]
        if "2024-05-01" <= d <= "2024-09-01" and f["form"][i] in ("DEFM14A", "8-K"):
            acc = f["accessionNumber"][i]; doc = f["primaryDocument"][i]
            u = "https://www.sec.gov/Archives/edgar/data/1593548/%s/%s" % (acc.replace("-",""), doc)
            tt = clean(get(u).text)
            if "$12.50" in tt:
                print("AGS doc:", d, f["form"][i], u)
                for m in list(re.finditer(r"[^.]{0,160}\$12\.50[^.]{0,160}\.", tt))[:2]:
                    print("   ", m.group(0).strip()[:340])
                break

# AMCR 分红: Amcor plc CIK 0001540240? 用 efts 检索 2025 年 dividend 6-K
print("\n=== Amcor 2025 dividend 检索 ===")
r2 = get("https://efts.sec.gov/LATEST/search-index?q=%22Amcor%22%20%22dividend%22&forms=6-K&dateRange=custom&startdt=2025-03-01&enddt=2025-08-01")
if r2:
    j2 = r2.json()
    for h in j2.get("hits", {}).get("hits", [])[:8]:
        s = h["_source"]
        print("  ", s.get("display_names"), s["file_date"], s.get("adsh"), h.get("_id"))
