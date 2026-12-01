# -*- coding: utf-8 -*-
"""试点验证：WPX / FIT / CSPR 的修复计算基础数据。"""
import pandas as pd

pq_path = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet"
cols = ["permno","date","eom","ticker","company_name","prc","me","ret","ret_exc","ret_exc_lead1m"]
pq = pd.read_parquet(pq_path, columns=cols)
pq["eom"] = pd.to_datetime(pq["eom"]); pq["date"] = pd.to_datetime(pq["date"])
pq["rf"] = pq["ret"] - pq["ret_exc"]

def show(permno, label):
    rows = pq[pq.permno == permno].sort_values("eom")
    win = rows[(rows.eom >= "2020-10-31") & (rows.eom <= "2022-03-31")]
    print(f"--- {label} (permno {permno}) ---")
    print(win[["eom","ticker","prc","rf","ret_exc_lead1m"]].to_string(index=False))

# WPX 13141, FIT 15390, CSPR 19202；收购方 DVN
show(13141, "WPX")
show(15390, "FIT")
show(19202, "CSPR")
# DVN 的 permno：找 2021 年 1-2 月 ticker=DVN
dvn = pq[(pq.ticker == "DVN") & (pq.eom >= "2020-12-31") & (pq.eom <= "2021-03-31")]
print("--- DVN rows (by ticker) ---")
print(dvn[["permno","eom","ticker","prc","rf","ret_exc_lead1m"]].to_string(index=False))
# 各月 rf 参考
rf_months = pq[(pq.eom >= "2020-12-31") & (pq.eom <= "2022-03-31")].groupby("eom")["rf"].median()
print("--- 月中位 rf ---")
print(rf_months.to_string())
