# -*- coding: utf-8 -*-
import pandas as pd
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","company_name","prc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
# JNPR 86979 在 2025-05 ~ 2026-08 的行（看是否一直有标签=正常交易）
rows = pq[(pq.permno == 86979) & (pq.eom >= "2025-04-30")].sort_values("eom")
print("--- JNPR (permno 86979) 2025-05 起 ---")
print(rows[["eom","ticker","prc","ret_exc_lead1m"]].to_string(index=False))
# 检查 91 条中哪些在缺口月之后仍有后续行（说明该股继续存在，缺的可能另有原因）
wl = pd.read_csv(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair\worklist_91.csv")
wl["feature_eom"] = pd.to_datetime(wl["feature_eom"])
cnt = 0
print("--- 缺口月之后仍有多于0行的条目 ---")
for _, r in wl.iterrows():
    after = pq[(pq.permno == int(r["permno"])) & (pq.eom > r["feature_eom"] + pd.Timedelta(days=30))]
    if len(after) > 0:
        cnt += 1
        print(f"  {r['ticker_xlsx']:<6} permno={int(r['permno']):<8} 持有月={r['holding_month']:%Y-%m} 之后还有 {len(after)} 行，最后 eom={after.eom.max():%Y-%m-%d}")
print("总计数:", cnt)
