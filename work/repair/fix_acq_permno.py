# -*- coding: utf-8 -*-
import pandas as pd
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker"])
pq["eom"] = pd.to_datetime(pq["eom"])
last = pq.sort_values("eom").drop_duplicates(subset=["ticker"], keep="last")
perm = dict(zip(last["ticker"], last["permno"]))
print("VSAT:", perm.get("VSAT"), "| GREE:", perm.get("GREE"))

df = pd.read_csv(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair\records.csv")
df.loc[df.ticker == "RNET", "acquirer_permno"] = int(perm["VSAT"])
df.loc[df.ticker == "SPRT", "acquirer_permno"] = int(perm["GREE"])
df["acquirer_permno"] = df["acquirer_permno"].astype("Int64")
df.to_csv(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair\records.csv", index=False, encoding="utf-8-sig")
print(df[["ticker","acquirer_ticker","acquirer_permno"]].to_string(index=False))
