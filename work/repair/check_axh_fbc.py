# -*- coding: utf-8 -*-
import re, json, requests
import pandas as pd

UA_S = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
# stockanalysis.com AMCR dividends
try:
    r = requests.get("https://stockanalysis.com/api/symbol/s/amcr/dividends", headers=UA_S, timeout=15)
    print("stockanalysis HTTP", r.status_code, "len", len(r.text))
    j = r.json()
    rows = j.get("data", {}).get("history", j.get("data", [])) if isinstance(j, dict) else []
    for x in (j.get("data") or [])[:8]:
        print("   ", x)
except Exception as e:
    print("stockanalysis ERR", type(e).__name__, str(e)[:120])

pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret","ret_exc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]
for p, lab, s, e in [(22470,"AXH","2022-09-30","2023-01-31"), (84734,"FBC","2022-09-30","2023-02-28")]:
    rows = pq[(pq.permno == p) & (pq.eom >= s) & (pq.eom <= e)].sort_values("eom")
    print("---", lab, "---")
    print(rows[["eom","prc","rf","ret_exc_lead1m"]].to_string(index=False))
nycb = pq[(pq.ticker == "NYCB") & (pq.eom >= "2022-11-30") & (pq.eom <= "2023-02-28")].sort_values("eom")
print("--- NYCB ---")
print(nycb[["eom","prc","rf","ret_exc_lead1m"]].to_string(index=False))
