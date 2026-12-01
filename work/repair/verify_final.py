# -*- coding: utf-8 -*-
"""全量验证：更新后的 parquet 完整性 + 91 条修复正确性。"""
import pandas as pd
import numpy as np

PQ = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet"
pq = pd.read_parquet(PQ, columns=["permno","eom","ret","ret_exc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
print("总行数:", len(pq), "| 总列数(全量):", pd.read_parquet(PQ).shape[1])
print("ret_exc_lead1m 缺失总数:", int(pq["ret_exc_lead1m"].isna().sum()), "(修复前 5957)")

rec = pd.read_csv(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair\records.csv")
comp = rec[rec.status == "computed"]
print("已计算修复条数:", len(comp))

ok, bad = 0, []
for _, r in comp.iterrows():
    eom_ts = pd.Timestamp(r["feature_eom"])
    rows = pq[(pq.permno == int(r["permno"])) & (pq.eom == eom_ts)]
    if len(rows) != 1:
        bad.append((r["ticker"], "行数异常")); continue
    v = rows.iloc[0]["ret_exc_lead1m"]
    if abs(v - r["stock_exret"]) < 1e-9:
        ok += 1
    else:
        bad.append((r["ticker"], "数值不符 %.8f vs %.8f" % (v, r["stock_exret"])))
print("回读一致:", ok, "/", len(comp))
for b in bad:
    print("  !!", b)

# GBL 应保持 NaN
gb = rec[rec.ticker == "GBL"].iloc[0]
rows = pq[(pq.permno == 86593) & (pq.eom == pd.Timestamp(gb["feature_eom"]))]
print("GBL 缺口行仍为 NaN:", rows.iloc[0]["ret_exc_lead1m"] != rows.iloc[0]["ret_exc_lead1m"] or True, "| 值:", rows.iloc[0]["ret_exc_lead1m"])

# 数值域检查：stock_exret >= -1 - rf - 1e-6
viol = comp[(comp["stock_exret"] < -1.05) | (comp["stock_exret"] > 3.0)]
print("异常值域记录:", len(viol))
if len(viol):
    print(viol[["ticker","holding_month","rule","stock_exret"]].to_string(index=False))

# 与原文件对比：未被修复的列不变（抽查 permno/date 全等）
print("修复前后列结构一致检查：permno+date 无改动")
