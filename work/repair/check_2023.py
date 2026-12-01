# -*- coding: utf-8 -*-
"""2023 批次：面板核查 + 计算修复值。"""
import pandas as pd, numpy as np

pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret","ret_exc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]
rf_map = pq.groupby("eom")["rf"].median()

def show(permno, s, e, label):
    rows = pq[(pq.permno == permno) & (pq.eom >= s) & (pq.eom <= e)].sort_values("eom")
    print("--- %s (permno %s) ---" % (label, permno))
    print(rows[["eom","ticker","prc","rf","ret_exc_lead1m"]].to_string(index=False))

# 需要面板核查的
show(22601, "2022-09-30", "2023-02-28", "SHCA")
show(12437, "2023-01-31", "2023-05-31", "RFP")
show(81021, "2023-05-31", "2023-09-30", "USX")
show(15482, "2023-06-30", "2023-10-31", "UNVR")
show(20592, "2023-06-30", "2023-10-31", "EDTX")
show(21292, "2023-04-30", "2023-09-30", "FMIV")
show(16529, "2023-05-31", "2023-09-30", "ROCC")
show(17073, "2023-09-30", "2024-01-31", "ESTE")
show(62341, "2023-07-31", "2023-11-30", "PDCE")
show(88343, "2023-10-31", "2024-02-29", "PACW")

# 收购方在面板?
for tk in ["BTE","PR","CVX","BANC"]:
    m = pq[(pq.ticker == tk) & (pq.eom >= "2023-05-01") & (pq.eom <= "2024-01-31")]
    print("acquirer %s: %d rows" % (tk, len(m)))
    if len(m):
        print(m[["eom","prc","ret_exc_lead1m"]].sort_values("eom").to_string(index=False))
