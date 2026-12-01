# -*- coding: utf-8 -*-
import pandas as pd
BASE = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair"
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ret","ret_exc"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]
rf_map = pq.groupby("eom")["rf"].median()
def rf(hm):
    return float(rf_map[pd.Timestamp(hm) + pd.offsets.MonthEnd(0)])

def add(idx, tk, permno, name, hm, cash, eff, ltd, src):
    r = rf(hm)
    return dict(index=idx, ticker=tk, permno=permno, company_name=name, holding_month=hm,
        feature_eom=pd.Timestamp(hm) - pd.Timedelta(days=1), deal_type="cash_merger", rule="CASH_PRIOR",
        cash_per_share=cash, swap_ratio=None, acquirer_ticker=None, acquirer_permno=None,
        effective_date=eff, last_trading_day=ltd, stock_return=0.0, stock_exret=-r, rf=r,
        calc_note="现金 $%s/股已于 %s 到账；持有月为现金结转：总收益=0，超额=-rf。" % (cash, eff),
        sources=src, confidence="high", open_questions="", status="computed")

rows = [
 add(20, "HMTV", 13876, "HEMISPHERE MEDIA GROUP INC", "2022-10-01", 7.00, "2022-09-13", "2022-09-12",
     "https://www.sec.gov/Archives/edgar/data/1567345/000110465922099542/tm2225736d1_8k.htm | https://www.sec.gov/Archives/edgar/data/1567345/000135445722000515/primary_doc.xml"),
 add(21, "RNDB", 16183, "RANDOLPH BANCORP INC", "2022-11-01", 27.00, "2022-10-07", "2022-10-06",
     "https://www.sec.gov/Archives/edgar/data/1667161/000110465922107194/tm2227582d4_8k.htm | https://www.sec.gov/Archives/edgar/data/1667161/000135445722000564/primary_doc.xml"),
]
new_df = pd.DataFrame(rows)
old = pd.read_csv(BASE + r"\records.csv")
old_idx = set(old["index"].astype(int))
new_df = new_df[~new_df["index"].isin(old_idx)]
merged = pd.concat([old, new_df], ignore_index=True).sort_values("index")
merged.to_csv(BASE + r"\records.csv", index=False, encoding="utf-8-sig")
print("records.csv 总条数:", len(merged), "| 新增:", len(new_df))
