# -*- coding: utf-8 -*-
"""2022b 收尾(AXH/FBC) + 2025a 七条 计算入库。"""
import json, re, requests
import pandas as pd

BASE = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair"
UA_S = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0", "Referer": "https://finance.sina.com.cn/"}

def sina(sym):
    url = "https://stock.finance.sina.com.cn/usstock/api/jsonp_v2.php/var%20_" + sym + "=/US_MinKService.getDailyK?symbol=" + sym + "&___qn=3"
    r = requests.get(url, headers=UA_S, timeout=20)
    m = re.search(r"\((\[.*\])\)", r.text, re.S)
    return {b["d"]: float(b["c"]) for b in json.loads(m.group(1))}

pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret","ret_exc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]
rf_map = pq.groupby("eom")["rf"].median()
t2p = pq.sort_values("eom").drop_duplicates("ticker", keep="last").set_index("ticker")["permno"].to_dict()
def rf(hm):
    return float(rf_map[pd.Timestamp(hm) + pd.offsets.MonthEnd(0)])

# Amcor 除息检查：5月末日线
amcr = sina("amcr")
may_days = sorted(d for d in amcr if d.startswith("2025-05"))
last3 = may_days[-3:] if may_days else []
print("AMCR 5月最后三日:", [(d, amcr[d]) for d in last3])
may31 = max((d for d in amcr if d <= "2025-05-31"))
apr30 = max((d for d in amcr if d <= "2025-04-30"))
print("AMCR 4月末: %s %.4f -> 5月末: %s %.4f" % (apr30, amcr[apr30], may31, amcr[may31]))
amcr_ret = amcr[may31] / amcr[apr30] - 1

def R(idx, tk, permno, name, hm, deal, rule, sr, ex, note, conf="high", oq="", cash=None, ratio=None, acq=None, acq_perm=None, eff=None, ltd=None, srcs=None):
    return dict(index=idx, ticker=tk, permno=permno, company_name=name, holding_month=hm,
        feature_eom=pd.Timestamp(hm) - pd.Timedelta(days=1), deal_type=deal, rule=rule,
        cash_per_share=cash, swap_ratio=ratio, acquirer_ticker=acq, acquirer_permno=acq_perm,
        effective_date=eff, last_trading_day=ltd, stock_return=round(sr, 9) if sr is not None else None,
        stock_exret=round(ex, 9) if ex is not None else None, rf=rf(hm), calc_note=note,
        sources=srcs or "", confidence=conf, open_questions=oq, status="computed" if sr is not None else "pending")

rows = []
# ---- 2022b 收尾 ----
r_axh = rf("2022-12-01")
rows.append(R(24, "AXH", 22470, "INDUSTRIAL HUMAN CAPITAL INC", "2022-12-01", "liquidation", "CASH_PRIOR", 0.0, -r_axh,
    "SPAC 清算：98%公众股2022-10已按$10.2165赎回，2022-11-14解散生效并停牌（CRSP已将清算价值计入11月标签-0.8068）；剩余股最终分配约$10.21+（无SEC文件），12月无交易：现金/分配债权结转，总收益=0。",
    conf="medium", oq="剩余248,653股最终分配金额无官方文件（约$10.21+），若实际分配在12月且高于11月入账值，本修复或低估；建议iFinD核对。",
    cash=10.2165, eff="2022-11-14", ltd="2022-11-11",
    srcs="https://www.sec.gov/Archives/edgar/data/1848865/000110465922110304/tm2228983d1_8k.htm | https://www.sec.gov/Archives/edgar/data/1848865/000110465922118640/tm2231028d1_8k.htm"))
r_fbc = rf("2022-12-01")
ex_fbc = float(pq[(pq.permno == int(t2p["NYCB"])) & (pq.eom == pd.Timestamp("2022-11-30"))].iloc[0]["ret_exc_lead1m"])
rows.append(R(25, "FBC", 84734, "FLAGSTAR BANCORP INC", "2022-12-01", "stock_swap", "SWAP_PRIOR", ex_fbc + r_fbc, ex_fbc,
    "2022-12-01盘前生效：每股4.0151股NYCB（11月末价37.54=4.0151*NYCB 9.35，比例市场验证）；12月收益=NYCB当月总收益 %.6f" % (ex_fbc + r_fbc),
    ratio=4.0151, acq="NYCB", acq_perm=int(t2p["NYCB"]), eff="2022-12-01", ltd="2022-11-30",
    srcs="https://www.sec.gov/Archives/edgar/data/1033012/000119312522295983/d267941d8k.htm"))

# ---- 2025a ----
# SCWX: CASH_IN_MONTH 8.50/8.51-1
r1 = rf("2025-02-01"); sr1 = 8.50/8.51 - 1
rows.append(R(63, "SCWX", 16020, "SECUREWORKS CORP", "2025-02-01", "cash_merger", "CASH_IN_MONTH", sr1, sr1 - r1,
    "2025-02-03生效：每股$8.50现金（Sophos）；2月收益=8.50/1月末收盘8.51-1=%.6f" % sr1,
    cash=8.50, eff="2025-02-03", ltd="2025-02-03",
    srcs="https://www.sec.gov/Archives/edgar/data/1468666/000095014225000239/eh250585750_8k.htm | https://www.sec.gov/Archives/edgar/data/1468666/000135445725000059/xslF25X02/primary_doc.xml"))
# BERY: SWAP_EXT AMCR
r2 = rf("2025-05-01")
rows.append(R(64, "BERY", 13604, "BERRY GLOBAL GROUP INC", "2025-05-01", "stock_swap", "SWAP_EXT", amcr_ret + r2, amcr_ret,
    "2025-04-30生效：每股7.25股Amcor(AMCR)；AMCR不在面板，5月收益=新浪日K线 5月末收盘%.4f/4月末收盘%.4f-1=%.6f（AMCR若5/29除息$0.1275，总收益需加回约+1.39%%，见待核实）" % (amcr[may31], amcr[apr30], amcr_ret),
    conf="medium", oq="Amcor 2025年5月30日前后是否除息（每季约$0.1275）需iFinD核实；若5月内除息，5月总收益应约为 %.6f。" % ((amcr[may31]+0.1275)/amcr[apr30]-1),
    ratio=7.25, acq="AMCR", eff="2025-04-30", ltd="2025-04-30",
    srcs="https://www.sec.gov/Archives/edgar/data/1378992/000110465925042492/tm2513602d1_8k.htm | https://stock.finance.sina.com.cn/usstock (AMCR 日K线)"))
# ENFN: MIXED_PRIOR 5.85现金 + 0.2159 CWAN
r3 = rf("2025-05-01")
cw = float(pq[(pq.permno == int(t2p["CWAN"])) & (pq.eom == pd.Timestamp("2025-04-30"))].iloc[0]["prc"])
ex_cw = float(pq[(pq.permno == int(t2p["CWAN"])) & (pq.eom == pd.Timestamp("2025-04-30"))].iloc[0]["ret_exc_lead1m"])
s3 = 0.2159 * cw / (5.85 + 0.2159 * cw)
sr3 = s3 * (ex_cw + r3)
ex3 = s3 * ex_cw - (1 - s3) * r3
rows.append(R(65, "ENFN", 22086, "ENFUSION INC", "2025-05-01", "mixed", "MIXED_PRIOR", sr3, ex3,
    "2025-04-21生效：每股$5.85现金+0.2159股CWAN（FPS=$23.2440<阈值，8-K定值0.2159）；5月股票权重=%.4f（CWAN 4月末价%.2f），CWAN 5月超额=%+.5f；现金闲置" % (s3, cw, ex_cw),
    cash=5.85, ratio=0.2159, acq="CWAN", acq_perm=int(t2p["CWAN"]), eff="2025-04-21", ltd="2025-04-17",
    srcs="https://www.sec.gov/Archives/edgar/data/1868912/000110465925036869/tm2512751d1_8k.htm"))
# ATSG: CASH_PRIOR
r4 = rf("2025-05-01")
rows.append(R(66, "ATSG", 90716, "AIR TRANSPORT SERVICES GROUP INC", "2025-05-01", "cash_merger", "CASH_PRIOR", 0.0, -r4,
    "现金 $22.50/股已于 2025-04-11 到账（Stonepeak）；持有月为现金结转：总收益=0。",
    cash=22.50, eff="2025-04-11", ltd="2025-04-10",
    srcs="https://www.sec.gov/Archives/edgar/data/894081/000095010325004720/dp227549_8k.htm | https://www.sec.gov/Archives/edgar/data/894081/000135445725000328/xslF25X02/primary_doc.xml"))
# JWN: CASH_PRIOR
r5 = rf("2025-06-01")
rows.append(R(67, "JWN", 57817, "NORDSTROM INC", "2025-06-01", "cash_merger", "CASH_PRIOR", 0.0, -r5,
    "2025-05-20生效：每股$24.25现金+特别股息（2025-05-27支付）；6月为现金结转：总收益=0。",
    cash=24.25, eff="2025-05-20", ltd="2025-05-20",
    srcs="https://www.sec.gov/Archives/edgar/data/72333/000110465925050982/tm2515470d12_8k.htm | https://www.sec.gov/Archives/edgar/data/72333/000087666125000371/xslF25X02/primary_doc.xml"))
# AGS: CASH_PRIOR
r6 = rf("2025-07-01")
rows.append(R(68, "AGS", 17252, "PLAYAGS INC", "2025-07-01", "cash_merger", "CASH_PRIOR", 0.0, -r6,
    "2025-06-30生效：每股$12.50现金（Brightstar）；7月为现金结转：总收益=0。",
    cash=12.50, eff="2025-06-30", ltd="2025-06-30",
    srcs="https://www.sec.gov/Archives/edgar/data/1593548/000119312525152781/d905928d8k.htm | https://www.sec.gov/Archives/edgar/data/1593548/000119312524173274/d822419ddefm14a.htm"))
# LSEA: CASH_PRIOR
r7 = rf("2025-07-01")
rows.append(R(69, "LSEA", 17890, "LANDSEA HOMES CORP", "2025-07-01", "cash_merger", "CASH_PRIOR", 0.0, -r7,
    "2025-06-25要约完成：每股$11.30现金；7月为现金结转：总收益=0。",
    cash=11.30, eff="2025-06-25", ltd="2025-06-24",
    srcs="https://www.sec.gov/Archives/edgar/data/1721386/000114036125023577/ef20050919_8k.htm | https://www.sec.gov/Archives/edgar/data/1721386/000135445725000572/xslF25X02/primary_doc.xml"))

new_df = pd.DataFrame(rows)
old = pd.read_csv(BASE + r"\records.csv")
old_idx = set(old["index"].astype(int))
new_df = new_df[~new_df["index"].isin(old_idx)]
merged = pd.concat([old, new_df], ignore_index=True).sort_values("index")
merged.to_csv(BASE + r"\records.csv", index=False, encoding="utf-8-sig")
print("\nrecords.csv 总条数:", len(merged), "| 新增:", len(new_df))
print(new_df[["index","ticker","holding_month","rule","stock_return","stock_exret","status"]].to_string(index=False))
