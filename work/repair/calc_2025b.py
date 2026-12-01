# -*- coding: utf-8 -*-
"""2025b 七条计算入库（最后一整批）。"""
import json
import pandas as pd

BASE = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair"
a25b = json.loads(open(BASE + r"\agent_out\batch_2025b.json", encoding="utf-8").read())["entries"]
src_map = {e["index"]: " | ".join(e.get("sources") or []) for e in a25b}
oq_map = {e["index"]: e.get("open_questions") or "" for e in a25b}

pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret","ret_exc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]
rf_map = pq.groupby("eom")["rf"].median()
t2p = pq.sort_values("eom").drop_duplicates("ticker", keep="last").set_index("ticker")["permno"].to_dict()
def rf(hm):
    return float(rf_map[pd.Timestamp(hm) + pd.offsets.MonthEnd(0)])

def R(idx, tk, permno, name, hm, deal, rule, sr, ex, note, conf="high", oq="", cash=None, ratio=None, acq=None, acq_perm=None, eff=None, ltd=None):
    return dict(index=idx, ticker=tk, permno=permno, company_name=name, holding_month=hm,
        feature_eom=pd.Timestamp(hm) - pd.Timedelta(days=1), deal_type=deal, rule=rule,
        cash_per_share=cash, swap_ratio=ratio, acquirer_ticker=acq, acquirer_permno=acq_perm,
        effective_date=eff, last_trading_day=ltd, stock_return=round(sr, 9) if sr is not None else None,
        stock_exret=round(ex, 9) if ex is not None else None, rf=rf(hm), calc_note=note,
        sources=src_map.get(idx, ""), confidence=conf, open_questions=oq_map.get(idx, "") + ((" " + oq) if oq else ""),
        status="computed" if sr is not None else "pending")

rows = []
# EVRI: 现金 7 月内到账
r1 = rf("2025-07-01"); sr1 = 14.25/14.24 - 1
rows.append(R(70, "EVRI", 90885, "EVERI HOLDINGS INC", "2025-07-01", "cash_merger", "CASH_IN_MONTH", sr1, sr1 - r1,
    "2025-07-01生效：每股$14.25现金（Apollo/IGT合并）；7月收益=14.25/6月末收盘14.24-1=%.6f" % sr1,
    cash=14.25, eff="2025-07-01", ltd="2025-06-30"))
# FARO / JNPR / AMED / GHLD: 现金结转
r2 = rf("2025-08-01")
rows.append(R(71, "FARO", 85372, "FARO TECHNOLOGIES INC", "2025-08-01", "cash_merger", "CASH_PRIOR", 0.0, -r2,
    "现金 $44.00/股已于 2025-07-21 到账（AMETEK）；持有月为现金结转：总收益=0。", cash=44.0, eff="2025-07-21", ltd="2025-07-18"))
rows.append(R(72, "JNPR", 86979, "JUNIPER NETWORKS INC", "2025-08-01", "cash_merger", "CASH_PRIOR", 0.0, -r2,
    "现金 $40.00/股已于 2025-07-02 到账（HPE 交易完成、并未终止）；持有月为现金结转：总收益=0。", cash=40.0, eff="2025-07-02", ltd="2025-07-01"))
# STR -> VNOM
r3 = rf("2025-09-01")
ex3 = float(pq[(pq.permno == int(t2p["VNOM"])) & (pq.eom == pd.Timestamp("2025-08-31"))].iloc[0]["ret_exc_lead1m"])
rows.append(R(73, "STR", 16905, "SITIO ROYALTIES CORP NEW", "2025-09-01", "stock_swap", "SWAP_PRIOR", ex3 + r3, ex3,
    "2025-08-19生效：每股0.4855股New Viper(VNOM)（Kimbell交易已被Viper交易取代）；9月收益=VNOM当月总收益 %.6f" % (ex3 + r3),
    ratio=0.4855, acq="VNOM", acq_perm=int(t2p["VNOM"]), eff="2025-08-19", ltd="2025-08-18"))
rows.append(R(74, "AMED", 80795, "AMEDISYS INC", "2025-09-01", "cash_merger", "CASH_PRIOR", 0.0, -r3,
    "现金 $101.00/股已于 2025-08-14 到账（UnitedHealth）；持有月为现金结转：总收益=0。", cash=101.0, eff="2025-08-14", ltd="2025-08-13"))
# OPOF: 混合 40% 现金 + 60% 1.14 TOWN，9/1 生效
r5 = rf("2025-09-01")
town_sep = float(pq[(pq.permno == int(t2p["TOWN"])) & (pq.eom == pd.Timestamp("2025-09-30"))].iloc[0]["prc"])
opof_aug = 42.10
sr5 = (0.4*41.0 + 0.6*1.14*town_sep) / opof_aug - 1
rows.append(R(75, "OPOF", 88183, "OLD POINT FINL CORP", "2025-09-01", "mixed", "MIXED_IN_MONTH", sr5, sr5 - r5,
    "2025-09-01生效：每股可选$41.00现金或1.14股TOWN，按40%%现金/60%%换股配售；9月收益=(0.4*41+0.6*1.14*TOWN_0930收盘%.2f)/OPOF_0829收盘%.2f-1=%.6f" % (town_sep, opof_aug, sr5),
    cash=41.0, ratio=1.14, acq="TOWN", acq_perm=int(t2p["TOWN"]), eff="2025-09-01", ltd="2025-08-29"))
# GHLD: 现金结转
r6 = rf("2025-12-01")
rows.append(R(76, "GHLD", 19898, "GUILD HOLDINGS CO", "2025-12-01", "cash_merger", "CASH_PRIOR", 0.0, -r6,
    "现金 $20.00/股已于 2025-11-28 到账（Bayview 私有化）；持有月为现金结转：总收益=0。", cash=20.0, eff="2025-11-28", ltd="2025-11-26"))

new_df = pd.DataFrame(rows)
old = pd.read_csv(BASE + r"\records.csv")
old_idx = set(old["index"].astype(int))
new_df = new_df[~new_df["index"].isin(old_idx)]
merged = pd.concat([old, new_df], ignore_index=True).sort_values("index")
merged.to_csv(BASE + r"\records.csv", index=False, encoding="utf-8-sig")
print("records.csv 总条数:", len(merged), "| 新增:", len(new_df))
print(new_df[["index","ticker","holding_month","rule","stock_return","stock_exret","status"]].to_string(index=False))
print("\n--- 全部状态分布 ---")
print(merged.groupby(["status","rule"]).size().to_string())
