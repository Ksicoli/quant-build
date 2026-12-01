# -*- coding: utf-8 -*-
import pandas as pd
xlsx = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair\缺口清单_副本.xlsx"
raw = pd.read_excel(xlsx, sheet_name="缺口清单", header=None)
print("shape:", raw.shape)
print("col0 dtype:", raw[0].dtype)
print("col0 head (rows 5..12):")
print(raw[0].iloc[5:13].tolist())
print("col0 tail:")
print(raw[0].tail(8).tolist())
print("permno col dtype:", raw[3].dtype, "| tail:", raw[3].tail(5).tolist())
