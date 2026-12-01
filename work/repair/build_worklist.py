# -*- coding: utf-8 -*-
"""把 91 条缺口与 parquet 内部数据对齐，生成工作底表。"""
import pandas as pd

base = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech"
xlsx = base + r"\work\repair\缺口清单_副本.xlsx"
pq_path = base + r"\chars_final_with_names.parquet"

df = pd.read_excel(xlsx, sheet_name="缺口清单", header=5)
df.columns = ["holding_month","ticker","company_name","permno","affected_groups","priority",
              "claimer","progress","event_date","hints","source_links","supplement","new_links","to_verify"]
df = df.dropna(subset=["holding_month"]).reset_index(drop=True)
df["holding_month"] = df["holding_month"].apply(pd.Timestamp)
df["permno"] = df["permno"].astype("Int64")
print("缺口条数:", len(df), "| 唯一permno:", df.permno.nunique(), "| 唯一持有月:", df.holding_month.nunique())

pq = pd.read_parquet(pq_path, columns=["permno","date","eom","ticker","company_name","prc","me",
                                       "ret","ret_exc","ret_exc_lead1m","ticker_name_reference_date"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["date"] = pd.to_datetime(pq["date"])
pq["implied_rf"] = pq["ret"] - pq["ret_exc"]
rf_map = pq.groupby("eom")["implied_rf"].median()

# 每条缺口对应的特征月末 eom = 持有月月初 - 1 天
df["feature_eom"] = df["holding_month"] - pd.Timedelta(days=1)

key = df.merge(pq, left_on=["permno","feature_eom"], right_on=["permno","eom"],
               how="left", suffixes=("_xlsx","_pq"), indicator=True)
# 持有月 u 的无风险利率 = 面板第 u 月 eom 的隐含 rf（横截面相同）
key["rf_holding"] = pd.to_datetime(key["holding_month"]) + pd.offsets.MonthEnd(0)
key["rf_holding"] = key["rf_holding"].map(rf_map)

print("\nmerge indicator:\n", key["_merge"].value_counts(dropna=False).to_string())
print("\nret_exc_lead1m 缺失(应=91):", int(key["ret_exc_lead1m"].isna().sum()), "/", len(key))
print("prc 缺失:", int(key["prc"].isna().sum()), "| me 缺失:", int(key["me"].isna().sum()))
print("rf_holding 缺失:", int(key["rf_holding"].isna().sum()))
print("ticker xlsx vs pq 不一致数:", int((key["ticker_xlsx"] != key["ticker_pq"]).sum()))

cols = ["holding_month","feature_eom","permno","ticker_xlsx","ticker_pq","company_name_xlsx",
        "company_name_pq","prc","me","rf_holding","ret_exc_lead1m","affected_groups","priority",
        "event_date","hints","source_links"]
out = key[cols].copy()
out.to_csv(base + r"\work\repair\worklist_91.csv", index=False, encoding="utf-8-sig")
print("\nsaved worklist_91.csv")
print(out[["holding_month","ticker_xlsx","prc","rf_holding"]].head(6).to_string())
