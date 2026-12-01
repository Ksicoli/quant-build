# -*- coding: utf-8 -*-
import pandas as pd
xlsx = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair\缺口清单_副本.xlsx"
df = pd.read_excel(xlsx, sheet_name="缺口清单", header=5)
df.columns = ["holding_month","ticker","company_name","permno","affected_groups","priority",
              "claimer","progress","event_date","hints","source_links","supplement","new_links","to_verify"]
df = df.dropna(subset=["holding_month"]).reset_index(drop=True)
out = df[["holding_month","ticker","permno","affected_groups","priority","event_date","hints","source_links"]]
out.to_csv(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair\hints_full.csv", index=False, encoding="utf-8-sig")
for i, r in out.iterrows():
    h = str(r["hints"]) if pd.notna(r["hints"]) else ""
    s = str(r["source_links"]) if pd.notna(r["source_links"]) else ""
    print(f"[{i:02d}] {r['holding_month']:%Y-%m} {r['ticker']:<6} prio={r['priority'] if pd.notna(r['priority']) else '-':<3} 事件={r['event_date']}")
    print(f"     线索: {h}")
    print(f"     链接: {s[:180]}")
