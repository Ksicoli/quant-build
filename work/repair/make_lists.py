# -*- coding: utf-8 -*-
import pandas as pd
xlsx = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair\缺口清单_副本.xlsx"
df = pd.read_excel(xlsx, sheet_name="缺口清单", header=5)
df.columns = ["holding_month","ticker","company_name","permno","affected_groups","priority",
              "claimer","progress","event_date","hints","source_links","supplement","new_links","to_verify"]
df = df.dropna(subset=["holding_month"]).reset_index(drop=True)
df["year"] = pd.to_datetime(df["holding_month"]).dt.year
df["permno"] = df["permno"].astype("Int64")
for y in [2022, 2023, 2024, 2025, 2026]:
    sub = df[df.year == y]
    print(f"===== {y} ({len(sub)} entries) =====")
    for i, r in sub.iterrows():
        print(f'{i} | {r["ticker"]} | {r["company_name"]} | {r["permno"]} | {r["holding_month"]:%Y-%m}')
