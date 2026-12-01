# -*- coding: utf-8 -*-
import pandas as pd

dst = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair\缺口清单_副本.xlsx"
xl = pd.ExcelFile(dst, engine="openpyxl")
df = xl.parse("缺口清单", header=None)
print("rows 36..97 of 缺口清单:")
print(df.iloc[35:97, :6].to_string(max_colwidth=30))
print()
print("=" * 90)
df2 = xl.parse("查找说明", header=None)
print("查找说明 shape:", df2.shape)
for i, row in df2.iterrows():
    vals = [repr(v) for v in row.tolist() if pd.notna(v)]
    if vals:
        print(f"r{i}: " + " | ".join(vals))
