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

# ATSG: 更宽窗口
print("=== ATSG 2025 全部相关文件 ===")
r = get("https://data.sec.gov/submissions/CIK0000894081.json")
if r:
    j = r.json(); f = j["filings"]["recent"]
    for i in range(len(f["form"])):
        d = f["filingDate"][i]
        if "2025-01-01" <= d <= "2025-08-01" and f["form"][i] in ("8-K","25-NSE","25","SC 13E3","SC14D9C","DEFM14A"):
            acc = f["accessionNumber"][i]; doc = f["primaryDocument"][i]
            print(" ", d, f["form"][i], "https://www.sec.gov/Archives/edgar/data/894081/%s/%s" % (acc.replace("-",""), doc))
            if f["form"][i] in ("8-K",):
                t = clean(get("https://www.sec.gov/Archives/edgar/data/894081/%s/%s" % (acc.replace("-",""), doc)).text)
                for m in list(re.finditer(r"[^.]{0,240}(?:per share|in cash|completed)[^.]{0,240}\.", t, re.I))[:4]:
                    s = m.group(0).strip()
                    if any(k in s.lower() for k in ["cash", "share", "completed", "per "]):
                        print("    *", s[:300])

# AGS $12.50 引文
print("\n=== AGS 完成 8-K 对价 ===")
t = clean(get("https://www.sec.gov/Archives/edgar/data/1593548/000119312525152781/d905928d8k.htm").text)
for m in list(re.finditer(r"[^.]{0,260}(?:\$12\.[0-9]{2}|per share)[^.]{0,260}\.", t, re.I))[:6]:
    s = m.group(0).strip()
    if "$" in s or "per share" in s.lower():
        print("  *", s[:320])

# ENFN Final Parent Stock Price
print("\n=== ENFN Final Parent Stock Price ===")
t2 = clean(get("https://www.sec.gov/Archives/edgar/data/1868912/000110465925036869/tm2512751d1_8k.htm").text)
for m in list(re.finditer(r"[^.]{0,260}Final Parent Stock Price[^.]{0,260}\.", t2, re.I))[:6]:
    print("  *", m.group(0).strip()[:340])

# 面板核查
print("\n=== 面板核查 ===")
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret","ret_exc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
for tk, s, e, lab in [("AMCR","2025-04-01","2025-07-31","AMCR"), ("CWAN","2025-04-01","2025-07-31","CWAN")]:
    rows = pq[(pq.ticker == tk) & (pq.eom >= s) & (pq.eom <= e)].sort_values("eom")
    print("---", lab, len(rows), "rows ---")
    print(rows[["eom","prc","ret_exc_lead1m"]].to_string(index=False) if len(rows) else "  not in panel")
for p, lab in [(16020,"SCWX"),(17890,"LSEA"),(17252,"AGS"),(57817,"JWN")]:
    rows = pq[(pq.permno == p) & (pq.eom >= "2025-01-31") & (pq.eom <= "2025-08-31")].sort_values("eom")
    print("---", lab, "---")
    print(rows[["eom","prc","ret_exc_lead1m"]].to_string(index=False))
