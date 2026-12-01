# -*- coding: utf-8 -*-
import re, time, requests
import pandas as pd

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

# LJPC / SMED 精确金额
t = clean(get("https://www.sec.gov/Archives/edgar/data/920465/000119312522226110/d399465d8k.htm").text)
for m in list(re.finditer(r"at a purchase price of \$6\.[0-9]+", t, re.I))[:2]:
    print("LJPC:", m.group(0))
t2 = clean(get("https://www.sec.gov/Archives/edgar/data/898770/000114036122030856/brhc10041236_8k.htm").text)
for m in list(re.finditer(r"at a purchase price per Share of \$8\.[0-9]+", t2, re.I))[:2]:
    print("SMED:", m.group(0))

# SC: efts 检索完成 8-K
r = get('https://efts.sec.gov/LATEST/search-index?q=%22SANTANDER%20CONSUMER%20USA%20HOLDINGS%22&forms=8-K&dateRange=custom&startdt=2022-01-20&enddt=2022-02-15')
if r:
    j = r.json()
    for h in j.get("hits", {}).get("hits", [])[:6]:
        s = h["_source"]
        print("SC efts:", s.get("display_names"), s["form"], s["file_date"], s.get("adsh"), h.get("_id"))
else:
    print("SC efts fail")

# SAFM 完成 8-K
r2 = get("https://data.sec.gov/submissions/CIK0000812128.json")
if r2:
    j = r2.json(); f = j["filings"]["recent"]
    for i in range(len(f["form"])):
        d = f["filingDate"][i]
        if "2022-07-15" <= d <= "2022-08-05" and f["form"][i] in ("8-K","25-NSE","25"):
            acc = f["accessionNumber"][i]; doc = f["primaryDocument"][i]
            print("SAFM:", d, f["form"][i], "https://www.sec.gov/Archives/edgar/data/812128/%s/%s" % (acc.replace("-",""), doc))

# 面板验证：8 条现金案的 pre-gap 标签 vs cash/prev_price-1
print("\n=== 面板验证（pre-gap 标签 vs 对价/上月末价-1）===")
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","prc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
checks = [
    (14414, "SC", "2022-01-31", 41.50),
    (20568, "APR", "2022-03-31", 37.50),
    (81190, "VOLT", "2022-04-30", 6.00),
    (19622, "CMPI", "2022-05-31", 10.50),
    (10909, "CERN", "2022-06-30", 95.00),
    (11343, "SAFM", "2022-07-29", 203.00),
    (80640, "LJPC", "2022-08-31", 6.23),
    (92935, "SMED", "2022-08-31", 8.75),
]
for p, tk, eom_s, cash in checks:
    row = pq[(pq.permno == p) & (pq.eom == eom_s)]
    if row.empty:
        print(tk, ": 无行")
        continue
    r_ = row.iloc[0]
    prev = pq[(pq.permno == p) & (pq.eom < eom_s)].sort_values("eom").iloc[-1]
    lbl = prev["ret_exc_lead1m"]
    ratio = cash / prev["prc"] - 1
    print("%-6s 缺口行%s 前月标签=%+.5f  cash/前月末价-1=%+.5f  (前月末价=%.2f, 缺口行价=%.2f)" % (tk, eom_s, lbl, ratio, prev["prc"], r_["prc"]))
