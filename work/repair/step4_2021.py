# -*- coding: utf-8 -*-
import re, time, requests
import pandas as pd

UA = {"User-Agent": "FinTechGroup-ECON1501 student@example.com"}

def fetch(url):
    r = requests.get(url, headers=UA, timeout=30)
    t = re.sub(r"<[^>]+>", " ", r.text)
    for a, b in [("&#160;"," "),("&nbsp;"," "),("&#8220;",'"'),("&#8221;",'"'),("&ldquo;",'"'),("&rdquo;",'"'),("&#8217;","'"),("&rsquo;","'"),("&#167;","Sec."),("&#8212;","--")]:
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t)

print("=== MMAC 8-K (2021-08-13) ===")
t = fetch("https://www.sec.gov/Archives/edgar/data/1003201/000110465921104715/tm2125050d1_8k.htm")
print("len:", len(t))
for pat in [r"[^.]{0,240}(?:cash|shares of|converted|merged)[^.]{0,280}\."]:
    for m in list(re.finditer(pat, t, re.I))[:8]:
        s = m.group(0).strip()
        if any(k in s for k in ["cash", "share", "per", "merger", "Merger", "converted", "conversion"]):
            print(" *", s[:480])

print("\n=== MAAC 8-K (2021-10-01) ===")
t2 = fetch("https://www.sec.gov/Archives/edgar/data/1819263/000110465921121429/tm2128608d2_8k.htm")
print("len:", len(t2))
for m in list(re.finditer(r"[^.]{0,240}(?:converted|conversion|exchange|Roivant common)[^.]{0,280}\.", t2, re.I))[:10]:
    s = m.group(0).strip()
    if any(k in s.lower() for k in ["converted", "conversion", "exchange", "share", "roivant"]):
        print(" *", s[:480])

print("\n=== 面板中找 ROIVANT / CDRO ===")
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","company_name","prc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
m = pq[pq["company_name"].str.contains("ROIVANT", case=False, na=False)]
print("ROIVANT rows:", len(m))
if len(m):
    print(m.groupby("ticker")["permno"].nunique().to_string())
m2 = pq[pq["company_name"].str.contains("CODERE", case=False, na=False)]
print("CODERE rows:", len(m2))
if len(m2):
    print(m2.groupby("ticker")["permno"].nunique().to_string())
