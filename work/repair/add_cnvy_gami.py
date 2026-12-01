# -*- coding: utf-8 -*-
import re, json, requests
import pandas as pd

UA_S = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0", "Referer": "https://finance.sina.com.cn/"}

# 1) Sina 试 GAMI (OTC)
for sym in ["gami", "gbl"]:
    url = "https://stock.finance.sina.com.cn/usstock/api/jsonp_v2.php/var%20_" + sym + "=/US_MinKService.getDailyK?symbol=" + sym + "&___qn=3"
    try:
        r = requests.get(url, headers=UA_S, timeout=15)
        m = re.search(r"\((\[.*\])\)", r.text, re.S)
        if m:
            bars = json.loads(m.group(1))
            nov = [b for b in bars if "2022-10-25" <= b["d"] <= "2022-12-10"]
            print(sym, ": bars total", len(bars), "| 2022-10末~12初:")
            for b in nov:
                print("   ", b["d"], "close", b["c"])
        else:
            print(sym, ": no data, head:", r.text[:120])
    except Exception as e:
        print(sym, "ERR", e)

# 2) 加 CNVY 记录
BASE = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair"
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ret","ret_exc"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]
rf_map = pq.groupby("eom")["rf"].median()
r_nov = float(rf_map[pd.Timestamp("2022-11-30")])
rec = dict(index=22, ticker="CNVY", permno=21373, company_name="CONVEY HEALTH SOL HLDGS INC",
    holding_month="2022-11-01", feature_eom=pd.Timestamp("2022-10-31"), deal_type="cash_merger", rule="CASH_PRIOR",
    cash_per_share=10.5, swap_ratio=None, acquirer_ticker=None, acquirer_permno=None,
    effective_date="2022-10-07", last_trading_day="2022-10-06", stock_return=0.0, stock_exret=-r_nov, rf=r_nov,
    calc_note="现金 $10.50/股已于 2022-10-07 到账（TPG 私有化）；持有月为现金结转：总收益=0，超额=-rf。",
    sources="https://www.sec.gov/Archives/edgar/data/1787640/000095015722000727/form8-k.htm | https://www.sec.gov/Archives/edgar/data/1787640/000095015722000727/ex99-1.htm",
    confidence="high", open_questions="", status="computed")
old = pd.read_csv(BASE + r"\records.csv")
if 22 not in set(old["index"].astype(int)):
    old = pd.concat([old, pd.DataFrame([rec])], ignore_index=True).sort_values("index")
    old.to_csv(BASE + r"\records.csv", index=False, encoding="utf-8-sig")
print("records.csv 总条数:", len(old))
