# -*- coding: utf-8 -*-
import re, json, time, requests
import pandas as pd

UA = {"User-Agent": "FinTechGroup-ECON1501 student@example.com"}

def get(url, tries=3):
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=25)
            if r.status_code == 200:
                return r
            print(f"   [HTTP {r.status_code}] {url[:110]}")
        except Exception as e:
            print(f"   [ERR {type(e).__name__}] {url[:80]}")
        time.sleep(3)
    return None

def cik_of(company):
    r = get(f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&company={company}&type=&dateb=&owner=include&count=40&output=atom")
    if r is None:
        return None
    m = re.search(r"cik=(\d{7,10})", r.text)
    return int(m.group(1)) if m else None

def list_forms(cik, start, end, wanted):
    r2 = get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    if r2 is None:
        return
    j = r2.json()
    forms = j["filings"]["recent"]
    for i in range(len(forms["form"])):
        fdate = forms["filingDate"][i]
        if start <= fdate <= end and forms["form"][i] in wanted:
            acc = forms["accessionNumber"][i]
            doc = forms["primaryDocument"][i]
            print(f"   {fdate} {forms['form'][i]} https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-','')}/{doc}")

print("=== MMAC (CIK 0001003201) 2021-06~09 相关表格 ===")
list_forms(1003201, "2021-06-01", "2021-09-30", ("8-K","SC 13E3","SC14D9C","DEFM14A","425","DEF 14A"))

print("\n=== MAAC / Montes Archimedes ===")
cik = cik_of("Montes+Archimedes")
print("  CIK:", cik)
if cik:
    list_forms(cik, "2021-08-15", "2021-10-31", ("8-K","425","SC 13E3","DEFM14A","DEF 14A"))

print("\n=== Roivant Sciences ===")
cik2 = cik_of("Roivant")
print("  CIK:", cik2)
if cik2:
    list_forms(cik2, "2021-09-15", "2021-10-31", ("8-K","425"))

print("\n=== acquirers in panel ===")
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
for tk, win in [("VSAT","2021-04-01|2021-07-31"), ("GREE","2021-09-01|2021-12-31"),
                ("CDRO","2021-11-01|2022-02-28"), ("ROIV","2021-09-01|2021-12-31")]:
    s, e = win.split("|")
    rows = pq[(pq.ticker == tk) & (pq.eom >= s) & (pq.eom <= e)].sort_values("eom")
    print(f"--- {tk} ({len(rows)} rows) ---")
    print(rows[["eom","prc","ret_exc_lead1m"]].to_string(index=False) if len(rows) else "  not found")
