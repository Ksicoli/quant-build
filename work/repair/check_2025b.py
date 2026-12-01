# -*- coding: utf-8 -*-
import pandas as pd
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret","ret_exc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]
for p, lab, s, e in [(90885,"EVRI","2025-05-31","2025-09-30"), (1949543 if False else -1,"STR-skip","",""),
                     (16905,"STR","2025-07-31","2025-11-28"), (88183,"OPOF","2025-07-31","2025-11-28")]:
    if p == -1: continue
    rows = pq[(pq.permno == p) & (pq.eom >= s) & (pq.eom <= e)].sort_values("eom")
    print("---", lab, "---")
    print(rows[["eom","prc","rf","ret_exc_lead1m"]].to_string(index=False))
for tk, s, e, lab in [("VNOM","2025-08-01","2025-11-28","VNOM"), ("TOWN","2025-08-01","2025-11-28","TOWN")]:
    rows = pq[(pq.ticker == tk) & (pq.eom >= s) & (pq.eom <= e)].sort_values("eom")
    print("---", lab, len(rows), "rows ---")
    print(rows[["eom","prc","rf","ret_exc_lead1m"]].to_string(index=False) if len(rows) else "  not in panel")
