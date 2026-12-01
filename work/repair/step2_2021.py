# -*- coding: utf-8 -*-
import re, json, requests

UA = {"User-Agent": "FinTechGroup-ECON1501 student@example.com"}

def fetch(url):
    r = requests.get(url, headers=UA, timeout=30)
    t = re.sub(r"<[^>]+>", " ", r.text)
    t = re.sub(r"&#160;|&nbsp;", " ", t)
    t = re.sub(r"&#8220;|&#8221;|&ldquo;|&rdquo;", '"', t)
    t = re.sub(r"&#8217;|&rsquo;", "'", t)
    return re.sub(r"\s+", " ", t)

# 1) RNET 精确比例
t = fetch("https://www.sec.gov/Archives/edgar/data/1162112/000119312521145409/d181117d8k.htm")
print("=== RNET ratio sentence ===")
for m in re.finditer(r"[^.]*Viasat common stock[^.]*\.", t):
    s = m.group(0).strip()
    if re.search(r"\d", s):
        print(" ", s[:400])

# 2) efts 检索 MMAC / MAAC
def efts(q, sdt, edt, forms="8-K"):
    url = f"https://efts.sec.gov/LATEST/search-index?q={q}&forms={forms}&dateRange=custom&startdt={sdt}&enddt={edt}"
    return requests.get(url, headers=UA, timeout=30).json()

print("\n=== efts MMAC 8-K 2021-07~09 ===")
j = efts("%22MMA%20Capital%22", "2021-07-01", "2021-09-30")
for h in j.get("hits", {}).get("hits", [])[:6]:
    s = h["_source"]
    print(f"  {s['display_names'][0]} | {s['form']} | {s['file_date']} | {s['_id']} | adsh={s['adsh']}")

print("\n=== efts MAAC / Roivant 8-K 2021-09 ===")
j2 = efts("%22Montes%20Archimedes%22", "2021-08-15", "2021-10-31")
for h in j2.get("hits", {}).get("hits", [])[:6]:
    s = h["_source"]
    print(f"  {s['display_names'][0]} | {s['form']} | {s['file_date']} | {s['_id']} | adsh={s['adsh']}")

# 3) 面板中收购方检查
import pandas as pd
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret_exc_lead1m","ret","ret_exc"])
pq["eom"] = pd.to_datetime(pq["eom"])
print("\n=== acquirers in panel ===")
for tk, win in [("VSAT","2021-04-01|2021-07-31"), ("GREE","2021-09-01|2021-11-30"),
                ("CDRO","2021-11-01|2022-02-28"), ("ROIV","2021-09-01|2021-12-31")]:
    s, e = win.split("|")
    rows = pq[(pq.ticker == tk) & (pq.eom >= s) & (pq.eom <= e)]
    print(f"--- {tk} ---")
    print(rows[["eom","ticker","prc","ret_exc_lead1m"]].to_string(index=False) if len(rows) else "  (not found)")
