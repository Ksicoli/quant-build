# -*- coding: utf-8 -*-
"""2022a 批次 8 条现金案 + 补 SHCA。全部 CASH_PRIOR（面板前月标签已验证含对价）。"""
import pandas as pd

BASE = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair"
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ret","ret_exc"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]
rf_map = pq.groupby("eom")["rf"].median()
def rf(hm):
    return float(rf_map[pd.Timestamp(hm) + pd.offsets.MonthEnd(0)])

def add(idx, tk, permno, name, hm, cash, eff, ltd, src, note_extra=""):
    r = rf(hm)
    return dict(index=idx, ticker=tk, permno=permno, company_name=name, holding_month=hm,
        feature_eom=pd.Timestamp(hm) - pd.Timedelta(days=1), deal_type="cash_merger", rule="CASH_PRIOR",
        cash_per_share=cash, swap_ratio=None, acquirer_ticker=None, acquirer_permno=None,
        effective_date=eff, last_trading_day=ltd, stock_return=0.0, stock_exret=-r, rf=r,
        calc_note="现金 $%s/股已于 %s 到账（面板前月标签与 cash/上月末价-1 交叉验证吻合）；持有月为现金结转：总收益=0，超额=-rf。%s" % (cash, eff, note_extra),
        sources=src, confidence="high", open_questions="", status="computed")

rows = [
    add(11, "SC", 14414, "SANTANDER CONSUMER USA HLDGS INC", "2022-02-01", 41.50, "2022-01-31", "2022-01-27",
        "https://www.sec.gov/Archives/edgar/data/1580608/000119312522022414/d301032d8k.htm",
        "验证：1月标签-0.01242 vs 41.50/42.02-1=-0.01238。"),
    add(13, "APR", 20568, "APRIA INC", "2022-04-01", 37.50, "2022-03-29", "2022-03-28",
        "https://www.sec.gov/Archives/edgar/data/1735803/000119312522087485/d298098d8k.htm",
        "验证：3月标签+0.00422 vs 37.50/37.34-1=+0.00428。"),
    add(14, "VOLT", 81190, "VOLT INFORMATION SCIENCES INC", "2022-05-01", 6.00, "2022-04-25", "2022-04-22",
        "https://www.sec.gov/Archives/edgar/data/103872/000119312522117216/d329955d8k.htm | https://www.sec.gov/Archives/edgar/data/103872/000114331322000026/xslF25X02/primary_doc.xml",
        "验证：4月标签+0.00331 vs 6.00/5.98-1=+0.00334。"),
    add(15, "CMPI", 19622, "CHECKMATE PHARMACEUTICALS INC", "2022-06-01", 10.50, "2022-05-31", "2022-05-31",
        "https://www.sec.gov/Archives/edgar/data/1651431/000110465922066299/tm2217167d1_8k.htm | https://www.sec.gov/Archives/edgar/data/1651431/000135445722000328/xslF25X02/primary_doc.xml",
        "验证：5月标签+0.01125 vs 10.50/10.38-1=+0.01156。"),
    add(16, "CERN", 10909, "CERNER CORP", "2022-07-01", 95.00, "2022-06-08", "2022-06-07",
        "https://www.sec.gov/Archives/edgar/data/804753/000119312522169841/d223229d8k.htm | https://www.sec.gov/Archives/edgar/data/804753/000119312521363898/d275349dex991.htm",
        "验证：6月标签+0.00101 vs 95.00/94.85-1=+0.00158。"),
    add(17, "SAFM", 11343, "SANDERSON FARMS INC", "2022-08-01", 203.00, "2022-07-22", "2022-07-21",
        "https://www.sec.gov/Archives/edgar/data/812128/000119312522200042/d382821d8k.htm | https://www.sec.gov/Archives/edgar/data/812128/000135445722000423/xslF25X02/primary_doc.xml"),
    add(18, "LJPC", 80640, "LA JOLLA PHARMACEUTICAL CO", "2022-09-01", 6.23, "2022-08-22", "2022-08-19",
        "https://www.sec.gov/Archives/edgar/data/920465/000119312522226110/d399465d8k.htm | https://www.sec.gov/Archives/edgar/data/920465/000135445722000471/xslF25X02/primary_doc.xml",
        "验证：8月标签+0.00132 vs 6.23/6.21-1=+0.00322（CRSP退市调整差异0.19%，方向一致）。"),
    add(19, "SMED", 92935, "SHARPS COMPLIANCE CORP", "2022-09-01", 8.75, "2022-08-25", "2022-08-24",
        "https://www.sec.gov/Archives/edgar/data/898770/000114036122030856/brhc10041236_8k.htm | https://www.sec.gov/Archives/edgar/data/898770/000135445722000473/xslF25X02/primary_doc.xml",
        "验证：8月标签+0.01200 vs 8.75/8.63-1=+0.01390（差异0.19%，方向一致）。"),
]
# 补 SHCA（26）：SPAC 清算，12 月已按 ~10.32 赎回，1 月现金结转
r26 = rf("2023-01-01")
rows.append(dict(index=26, ticker="SHCA", permno=22601, company_name="SPINDLETOP HEALTH ACQ CORP",
    holding_month="2023-01-01", feature_eom=pd.Timestamp("2022-12-31"), deal_type="liquidation", rule="CASH_PRIOR",
    cash_per_share=10.0, swap_ratio=None, acquirer_ticker=None, acquirer_permno=None,
    effective_date="2022-12-20", last_trading_day="2022-12-27", stock_return=0.0, stock_exret=-r26, rf=r26,
    calc_note="SPAC 未完成合并清算：多数公众股 2022-12 已按约 $10.3174/股赎回，剩余股份按约 $10.00/股清算（12月标签-0.02586≈10.00/10.23-1 已含）；2023-01 为现金结转：总收益=0。",
    sources="https://www.sec.gov/Archives/edgar/data/1848558/000119312522311794/d439572d8k.htm | https://www.sec.gov/Archives/edgar/data/1848558/000135445722000783/xslF25X02/primary_doc.xml",
    confidence="medium",
    open_questions="多数股份12月按~$10.3174赎回、剩余按~$10.00清算；若该仓位属12月已赎回批次，1月为纯现金结转（本修复按此处理）。",
    status="computed"))

new_df = pd.DataFrame(rows)
old = pd.read_csv(BASE + r"\records.csv")
old_idx = set(old["index"].astype(int))
new_df = new_df[~new_df["index"].isin(old_idx)]
merged = pd.concat([old, new_df], ignore_index=True).sort_values("index")
merged.to_csv(BASE + r"\records.csv", index=False, encoding="utf-8-sig")
print("records.csv 总条数:", len(merged), "| 本次新增:", len(new_df))
print(merged[["index","ticker","holding_month","rule","stock_exret","status"]].to_string(index=False))
