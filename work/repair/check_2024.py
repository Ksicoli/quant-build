# -*- coding: utf-8 -*-
import pandas as pd
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret","ret_exc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]

# 收购方
for tk, s, e, lab in [("SATS","2023-12-01","2024-03-31","SATS(DISH)"), ("APA","2024-03-01","2024-06-30","APA(CPE)"),
                      ("BAM","2024-04-01","2024-08-31","BAM(AEL)"), ("CRGY","2024-07-01","2024-10-31","CRGY(SBOW)"),
                      ("COP","2024-11-01","2025-02-28","COP(MRO)"), ("GEAR","2024-11-01","2025-03-31","GEAR(VSTO)")]:
    rows = pq[(pq.ticker == tk) & (pq.eom >= s) & (pq.eom <= e)].sort_values("eom")
    print("---", lab, len(rows), "rows ---")
    print(rows[["eom","prc","rf","ret_exc_lead1m"]].to_string(index=False) if len(rows) else "  not in panel")

# 目标股关键行
for p, lab, s, e in [(20582,"CFIV","2023-10-31","2024-02-29"), (20878,"TBCP","2023-10-31","2024-02-29"),
                     (22544,"ENER","2023-10-31","2024-02-29"), (81696,"DISH","2023-11-30","2024-03-31"),
                     (20548,"NSTB","2023-12-31","2024-04-30"), (21313,"LCA","2024-01-31","2024-05-31"),
                     (80926,"CPE","2024-02-29","2024-06-30"), (89946,"AEL","2024-03-31","2024-08-31"),
                     (13253,"SLCA","2024-05-31","2024-10-31"), (56822,"NWLI","2024-05-31","2024-10-31"),
                     (66739,"SBOW","2024-05-31","2024-10-31"), (84084,"HIBB","2024-05-31","2024-10-31"),
                     (22100,"CNDA","2024-07-31","2024-12-31"), (20064,"AAN","2024-08-31","2025-01-31"),
                     (15069,"MRO","2024-10-31","2025-02-28"), (15168,"VSTO","2024-10-31","2025-02-28")]:
    rows = pq[(pq.permno == p) & (pq.eom >= s) & (pq.eom <= e)].sort_values("eom")
    print("---", lab, "(permno %d)" % p, "---")
    print(rows[["eom","prc","rf","ret_exc_lead1m"]].to_string(index=False))
