# -*- coding: utf-8 -*-
import pandas as pd
BASE = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair"
rec = dict(index=23, ticker="GBL", permno=86593, company_name="GAMCO INVESTORS INC",
    holding_month="2022-11-01", feature_eom=pd.Timestamp("2022-10-31"), deal_type="other", rule="PENDING",
    cash_per_share=None, swap_ratio=None, acquirer_ticker=None, acquirer_permno=None,
    effective_date="2022-10-06", last_trading_day="2022-10-06", stock_return=None, stock_exret=None, rf=None,
    calc_note="非并购：2022-10-06 自愿从 NYSE 退市，2022-10-07 起以 GAMI 代码转 OTCQX 继续交易。2022-11 收益需 OTC 报价；CRSP 面板无 OTC 数据，新浪/腾讯亦无 GAMI 历史行情，需用 iFinD 手工查询或如实披露缺口。",
    sources="https://www.sec.gov/Archives/edgar/data/1060349/000106034922000039/gbl8k091622.htm | https://www.sec.gov/Archives/edgar/data/1060349/000106034922000039/ex991091622.htm",
    confidence="high", open_questions="需要 GAMI(OTCQX) 2022-10-31 与 2022-11-30 收盘价；iFinD 可查，待组员提供。",
    status="pending")
old = pd.read_csv(BASE + r"\records.csv")
if 23 not in set(old["index"].astype(int)):
    old = pd.concat([old, pd.DataFrame([rec])], ignore_index=True).sort_values("index")
    old.to_csv(BASE + r"\records.csv", index=False, encoding="utf-8-sig")
print("records:", len(old))
