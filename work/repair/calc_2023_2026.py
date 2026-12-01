# -*- coding: utf-8 -*-
"""2023 + 2026 批次：计算修复值并追加到 records.csv。"""
import json, re, requests
import pandas as pd
import numpy as np

BASE = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair"
UA_S = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0", "Referer": "https://finance.sina.com.cn/"}

pq = pd.read_parquet(BASE + r"\..\chars_final_with_names.parquet" if False else r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret","ret_exc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]
rf_map = pq.groupby("eom")["rf"].median()
t2p = pq.sort_values("eom").drop_duplicates("ticker", keep="last").set_index("ticker")["permno"].to_dict()

def rf(hm):
    return float(rf_map[pd.Timestamp(hm) + pd.offsets.MonthEnd(0)])

def sina(sym, d1, d2):
    url = "https://stock.finance.sina.com.cn/usstock/api/jsonp_v2.php/var%20_" + sym + "=/US_MinKService.getDailyK?symbol=" + sym + "&___qn=3"
    r = requests.get(url, headers=UA_S, timeout=20)
    m = re.search(r"\((\[.*\])\)", r.text, re.S)
    bars = json.loads(m.group(1))
    return {b["d"]: float(b["c"]) for b in bars if d1 <= b["d"] <= d2}

# EDTX 真实价格
edtx = sina("edtx", "2023-06-01", "2023-09-15")
print("EDTX Sina closes:", {k: v for k, v in sorted(edtx.items()) if "2023-07" in k or "2023-08" in k})

# FFWM / FFIC 目标行核查
for p, lab in [(15064, "FFWM"), (82573, "FFIC")]:
    rows = pq[(pq.permno == p) & (pq.eom >= "2026-01-31")].sort_values("eom")
    print("---", lab, "---")
    print(rows[["eom","ticker","prc","ret_exc_lead1m"]].to_string(index=False))

# 读取代理 JSON 取 sources
a23 = json.loads(open(BASE + r"\agent_out\batch_2023.json", encoding="utf-8").read())["entries"]
a26 = json.loads(open(BASE + r"\agent_out\batch_2026.json", encoding="utf-8").read())["entries"]
src_map = {}
for e in a23 + a26:
    src_map[e["index"]] = " | ".join(e.get("sources") or [])

def R(idx, tk, permno, name, hm, deal, rule, sr, ex, note, conf="high", oq="", cash=None, ratio=None, acq=None, acq_perm=None, eff=None, ltd=None, srcs=None):
    return dict(index=idx, ticker=tk, permno=permno, company_name=name, holding_month=hm,
                feature_eom=pd.Timestamp(hm) - pd.Timedelta(days=1), deal_type=deal, rule=rule,
                cash_per_share=cash, swap_ratio=ratio, acquirer_ticker=acq, acquirer_permno=acq_perm,
                effective_date=eff, last_trading_day=ltd, stock_return=round(sr, 9) if sr is not None else None,
                stock_exret=round(ex, 9) if ex is not None else None, rf=rf(hm), calc_note=note,
                sources=srcs or src_map.get(idx, ""), confidence=conf, open_questions=oq,
                status="computed" if sr is not None else "pending")

rows = []
def cash_prior(idx, tk, p, name, hm, eff, ltd, cash, srcs=None, conf="high", oq=""):
    r = rf(hm)
    rows.append(R(idx, tk, p, name, hm, "cash_merger", "CASH_PRIOR", 0.0, -r,
        "现金 $%s/股已于 %s 到账（生效日前一月的面板标签已含对价）；持有月为现金结转：总收益=0，超额=-rf" % (cash, eff),
        conf=conf, oq=oq, cash=cash, eff=eff, ltd=ltd, srcs=srcs))
def swap_prior(idx, tk, p, name, hm, eff, ltd, acq, conf="high", oq="", ratio=None):
    ap = int(t2p[acq])
    ex = float(pq[(pq.permno == ap) & (pq.eom == pd.Timestamp(hm) - pd.Timedelta(days=1))].iloc[0]["ret_exc_lead1m"])
    r = rf(hm)
    rows.append(R(idx, tk, p, name, hm, "stock_swap", "SWAP_PRIOR", ex + r, ex,
        "换股已于 %s 生效，持仓=收购方 %s 股票；持有月收益=%s 当月总收益 %.6f" % (eff, acq, acq, ex + r),
        conf=conf, oq=oq, ratio=ratio, acq=acq, acq_perm=ap, eff=eff, ltd=ltd))

# ================= 2023 =================
cash_prior(27, "AVEO", 93301, "AVEO PHARMACEUTICALS INC", "2023-02-01", "2023-01-19", "2023-01-19", 15.0)
rows.append(R(28, "RFP", 12437, "RESOLUTE FOREST PRODUCTS INC", "2023-03-01", "cash_merger", "CASH_PRIOR",
    0.0, -rf("2023-03-01"),
    "2023-03-01生效：每股$20.50现金+1份CVR；面板2月标签-0.0592已含对价（20.50/1月末价21.71-1≈-0.0557），3月为现金结转：总收益=0。",
    conf="high", oq="CVR（非交易）未在2023-03兑现，本修复按现金部分计，报告中披露CVR未实现价值。",
    cash=20.5, eff="2023-03-01", ltd=None))
rows.append(R(29, "SIVB", 11786, "SVB FINANCIAL GROUP", "2023-04-01", "bank_failure", "WIPEOUT",
    -1.0, -1.0-rf("2023-04-01"),
    "2023-03-10 FDIC接管、控股公司2023-03-17破产；普通股无清偿，股权清零：总收益=-1。",
    eff="2023-03-10", ltd="2023-03-09"))
rows.append(R(30, "SBNY", 90090, "SIGNATURE BANK NEW YORK N Y", "2023-04-01", "bank_failure", "WIPEOUT",
    -1.0, -1.0-rf("2023-04-01"),
    "2023-03-12被NYDFS关闭、FDIC接管；股东不受保护，股权清零：总收益=-1。",
    conf="medium", oq="SBNY last_trading_day 文档未明示，推定为2023-03-10（收盘后停牌）。",
    eff="2023-03-12", ltd=None))
cash_prior(31, "AAWW", 91262, "ATLAS AIR WORLDWIDE HOLDINGS INC", "2023-04-01", "2023-03-17", None, 102.5)
cash_prior(32, "PRVB", 17973, "PROVENTION BIO INC", "2023-05-01", "2023-04-27", "2023-04-26", 25.0)
cash_prior(33, "TIG", 19572, "TREAN INSURANCE GROUP INC", "2023-05-01", "2023-04-21", None, 6.15)
cash_prior(34, "TA", 91727, "TRAVELCENTERS AMERICA INC", "2023-06-01", "2023-05-15", "2023-05-12", 86.0)
# ROCC: MIXED 7.49 BTE + 13.31，BTE 不在面板，用新浪
bte = sina("bte", "2023-06-01", "2023-08-15")
v0 = 7.49*bte["2023-06-30"] + 13.31
v1 = 7.49*bte["2023-07-31"] + 13.31
sr_rocc = v1/v0 - 1
rows.append(R(35, "ROCC", 16529, "RANGER OIL CORP", "2023-07-01", "mixed", "MIXED_EXT",
    sr_rocc, sr_rocc - rf("2023-07-01"),
    "2023-06-20生效：每股7.49股BTE+$13.31现金；7月收益=(7.49*BTE_0731收盘4.04+13.31)/(7.49*BTE_0630收盘3.26+13.31)-1=%.6f（新浪日K线，美元不复权；BTE 6/15除息后7月无除息）" % sr_rocc,
    cash=13.31, ratio=7.49, acq="BTE", eff="2023-06-20", ltd="2023-06-16",
    srcs=src_map[35] + " | https://stock.finance.sina.com.cn/usstock (BTE 日K线)"))
rows.append(R(36, "USX", 81021, "U S XPRESS ENTERPRISES INC NEW", "2023-07-01", "cash_merger", "CASH_IN_MONTH",
    6.15/6.14-1, 6.15/6.14-1-rf("2023-07-01"),
    "2023-07-01生效：每股$6.15现金；7月收益=6.15/6月末价6.14-1=%.6f" % (6.15/6.14-1),
    cash=6.15, eff="2023-07-01", ltd="2023-06-30"))
rows.append(R(37, "UNVR", 15482, "UNIVAR SOLUTIONS INC", "2023-08-01", "cash_merger", "CASH_IN_MONTH",
    36.15/36.14-1, 36.15/36.14-1-rf("2023-08-01"),
    "2023-08-01生效：每股$36.15现金；8月收益=36.15/7月末价36.14-1=%.6f" % (36.15/36.14-1),
    cash=36.15, eff="2023-08-01", ltd="2023-07-31"))
# EDTX: CRSP 已将赎回值 10.34 计入 7 月标签(-0.1456≈10.34/12.05-1)，8 月为现金结转
rows.append(R(38, "EDTX", 20592, "EDTECHX HOLDINGS ACQ CORP II", "2023-08-01", "liquidation", "CASH_PRIOR",
    0.0, -rf("2023-08-01"),
    "2023-08-31收盘后股份注销、按约$10.34/股赎回（8-K原文）；面板7月标签-0.1456已含赎回值(10.34/12.05-1≈-0.1419)；7月中旬曾发生清盘前逼空(新浪行情12.05->63.24后停牌)，但赎回价固定为$10.34，8月为现金结转：总收益=0。",
    conf="high", cash=10.34, eff="2023-08-31", ltd="2023-08-31",
    srcs=src_map[38] + " | https://stock.finance.sina.com.cn/usstock (EDTX 日K线)"),
)
rows.append(R(39, "FMIV", 21292, "FORUM MERGER IV CORP", "2023-08-01", "liquidation", "CASH_PRIOR",
    0.0, -rf("2023-08-01"),
    "2023-06-22收盘后股份注销、约$10.37/股清算，现金已于7月发放（7月标签含利息增值）；8月为现金结转：总收益=0。",
    conf="high", cash=10.37, eff="2023-06-22", ltd="2023-06-22"))
swap_prior(40, "PDCE", 62341, "PDC ENERGY INC", "2023-09-01", "2023-08-07", "2023-08-04", "CVX", ratio=0.4638)
cash_prior(41, "RETA", 16068, "REATA PHARMACEUTICALS INC", "2023-10-01", "2023-09-26", "2023-09-25", 172.5)
rows.append(R(42, "ESTE", 17073, "EARTHSTONE ENERGY INC", "2023-11-01", "stock_swap", "SWAP_IN_MONTH",
    1.446*13.14/21.17-1, 1.446*13.14/21.17-1-rf("2023-11-01"),
    "2023-11-01生效：每股1.446股PR；11月收益=1.446*PR_1130收盘13.14/ESTE_1031收盘21.17-1=%.6f（PR在面板内）" % (1.446*13.14/21.17-1),
    ratio=1.446, acq="PR", eff="2023-11-01", ltd="2023-10-31"))
cash_prior(43, "SCPL", 18573, "SCIPLAY CORP", "2023-11-01", "2023-10-23", "2023-10-20", 22.95)
cash_prior(44, "CIR", 87268, "CIRCOR INTERNATIONAL INC", "2023-11-01", "2023-10-18", "2023-10-17", 56.0)
cash_prior(45, "TRHC", 16308, "TABULA RASA HEALTHCARE INC", "2023-12-01", "2023-11-03", None, 10.5)
swap_prior(46, "PACW", 88343, "PACWEST BANCORP DE", "2023-12-01", "2023-11-30", "2023-11-30", "BANC", ratio=0.6569)

# ================= 2026 =================
swap_prior(77, "VTLE", 13124, "VITAL ENERGY INC", "2026-01-01", "2025-12-15", "2025-12-12", "CRGY", ratio=1.9062)
cash_prior(78, "K", 26825, "KELLANOVA", "2026-01-01", "2025-12-11", "2025-12-10", 83.5)
swap_prior(79, "CIVI", 13116, "CIVITAS RESOURCES INC", "2026-02-01", "2026-01-30", "2026-01-29", "SM", ratio=1.45)
swap_prior(80, "HOUS", 13622, "ANYWHERE REAL ESTATE INC", "2026-02-01", "2026-01-09", "2026-01-08", "COMP", ratio=1.436)
cash_prior(81, "FYBR", 21297, "FRONTIER COMMUNICATIONS PRNT", "2026-02-01", "2026-01-20", "2026-01-16", 38.5,
    oq="8-K交割文载$38.50/股（与外界传闻$20.18不同，以8-K为准）；last_trading_day 2026-01-16 为推定（01-19 MLK休市）。")
swap_prior(82, "ZEUS", 80375, "OLYMPIC STEEL INC", "2026-03-01", "2026-02-13", "2026-02-13", "RYI", ratio=1.7105)
swap_prior(83, "FFWM", 15064, "FIRST FOUNDATION INC", "2026-04-01", "2026-04-01", "2026-03-31", "FSUN", ratio=0.16083)
cash_prior(84, "AL", 12641, "AIR LEASE CORP", "2026-05-01", "2026-04-08", "2026-04-07", 65.0)
swap_prior(85, "CTRA", 76082, "COTERRA ENERGY INC", "2026-06-01", "2026-05-07", "2026-05-06", "DVN", ratio=0.70)
cash_prior(86, "CSGS", 83124, "CSG SYSTEMS INTERNATIONAL", "2026-06-01", "2026-05-14", "2026-05-13", 80.7)
cash_prior(87, "FONR", 37154, "FONAR CORP", "2026-07-01", "2026-06-03", "2026-06-02", 19.0)
cash_prior(88, "PRA", 76838, "PROASSURANCE CORP", "2026-07-01", "2026-06-26", "2026-06-25", 25.0)
swap_prior(89, "FFIC", 82573, "FLUSHING FINANCIAL CORP", "2026-07-01", "2026-06-01", "2026-06-01", "OCFC", ratio=0.85)
cash_prior(90, "KORE", 22132, "KORE GROUP HOLDINGS INC", "2026-08-01", "2026-07-21", "2026-07-20", 9.25)

new_df = pd.DataFrame(rows)
old = pd.read_csv(BASE + r"\records.csv")
old = old[old["index"] < 20] if False else old
# 去重后追加（2023/2026 未在旧记录中）
old_idx = set(old["index"].astype(int))
new_df = new_df[~new_df["index"].isin(old_idx)]
merged = pd.concat([old, new_df], ignore_index=True).sort_values("index")
merged.to_csv(BASE + r"\records.csv", index=False, encoding="utf-8-sig")
print("records.csv 总条数:", len(merged), "| 新增:", len(new_df))
print(merged[["index","ticker","holding_month","rule","stock_return","stock_exret","status"]].tail(40).to_string(index=False))
