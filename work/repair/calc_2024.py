# -*- coding: utf-8 -*-
"""2024 批次 16 条计算并入库。"""
import json, re, requests
import pandas as pd

BASE = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair"
UA_S = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0", "Referer": "https://finance.sina.com.cn/"}

a24 = json.loads(open(BASE + r"\agent_out\batch_2024.json", encoding="utf-8").read())["entries"]
src_map = {e["index"]: " | ".join(e.get("sources") or []) for e in a24}
oq_map = {e["index"]: e.get("open_questions") or "" for e in a24}
desc_map = {e["index"]: e.get("terminal_value_description") or "" for e in a24}

pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret","ret_exc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]
rf_map = pq.groupby("eom")["rf"].median()
t2p = pq.sort_values("eom").drop_duplicates("ticker", keep="last").set_index("ticker")["permno"].to_dict()
def rf(hm):
    return float(rf_map[pd.Timestamp(hm) + pd.offsets.MonthEnd(0)])

def sina(sym):
    url = "https://stock.finance.sina.com.cn/usstock/api/jsonp_v2.php/var%20_" + sym + "=/US_MinKService.getDailyK?symbol=" + sym + "&___qn=3"
    r = requests.get(url, headers=UA_S, timeout=20)
    m = re.search(r"\((\[.*\])\)", r.text, re.S)
    bars = json.loads(m.group(1))
    return {b["d"]: float(b["c"]) for b in bars}

# BAM (AEL 收购方) 2024-05/06 收盘
bam = sina("bam")
bam_may31 = max((d for d in bam if d <= "2024-05-31"), key=lambda d: d)
bam_jun28 = max((d for d in bam if d <= "2024-06-28"), key=lambda d: d)
bam_ret = bam[bam_jun28] / bam[bam_may31] - 1
print("BAM: %s close %.4f -> %s close %.4f = %+.5f" % (bam_may31, bam[bam_may31], bam_jun28, bam[bam_jun28], bam_ret))

def R(idx, tk, permno, name, hm, deal, rule, sr, ex, note, conf="high", oq="", cash=None, ratio=None, acq=None, acq_perm=None, eff=None, ltd=None, srcs=None):
    return dict(index=idx, ticker=tk, permno=permno, company_name=name, holding_month=hm,
        feature_eom=pd.Timestamp(hm) - pd.Timedelta(days=1), deal_type=deal, rule=rule,
        cash_per_share=cash, swap_ratio=ratio, acquirer_ticker=acq, acquirer_permno=acq_perm,
        effective_date=eff, last_trading_day=ltd, stock_return=round(sr, 9) if sr is not None else None,
        stock_exret=round(ex, 9) if ex is not None else None, rf=rf(hm), calc_note=note,
        sources=srcs or src_map.get(idx, ""), confidence=conf, open_questions=oq_map.get(idx, "") + ((" " + oq) if oq else ""),
        status="computed" if sr is not None else "pending")

rows = []
def cp(idx, tk, p, name, hm, eff, ltd, cash, conf="high", oq=""):
    r = rf(hm)
    rows.append(R(idx, tk, p, name, hm, "cash_merger", "CASH_PRIOR", 0.0, -r,
        "现金 $%s/股已于 %s 到账；持有月为现金结转：总收益=0，超额=-rf。" % (cash, eff), conf=conf, oq=oq, cash=cash, eff=eff, ltd=ltd))
def swp(idx, tk, p, name, hm, eff, ltd, acq, ratio=None, conf="high", oq=""):
    ap = int(t2p[acq])
    ex = float(pq[(pq.permno == ap) & (pq.eom == pd.Timestamp(hm) - pd.Timedelta(days=1))].iloc[0]["ret_exc_lead1m"])
    r = rf(hm)
    rows.append(R(idx, tk, p, name, hm, "stock_swap", "SWAP_PRIOR", ex + r, ex,
        "换股已于 %s 生效（每股 %s 股 %s）；持有月收益=%s 当月总收益 %.6f" % (eff, ratio, acq, acq, ex + r),
        conf=conf, oq=oq, ratio=ratio, acq=acq, acq_perm=ap, eff=eff, ltd=ltd))

# 1-3 SPAC 清算 (CFIV/TBCP/ENER) -> 1月现金结转
cp(47, "CFIV", 20582, "CF ACQUISITION CORP IV", "2024-01-01", "2023-12-07", "2023-12-07", 10.57)
cp(48, "TBCP", 20878, "THUNDER BRIDGE CAP PRTNR III INC", "2024-01-01", "2023-12-11", "2023-12-11", 10.22)
rows.append(R(49, "ENER", 22544, "ACCRETION ACQUISITION CORP", "2024-01-01", "liquidation", "CASH_PRIOR", 0.0, -rf("2024-01-01"),
    "SPAC 清算：每股赎回约 $10.56（12月末价10.5601≈赎回值），12月已入账；2024-01 现金结转：总收益=0。",
    conf="medium", cash=10.56, eff="2023-12-26", ltd=None))
# 4 DISH -> SATS
swp(50, "DISH", 81696, "DISH NETWORK CORP", "2024-01-01", "2023-12-31", "2023-12-29", "SATS", ratio=0.350877)
# 5 NSTB -> 固定分配请求权，2月无交易价值不变
r5 = rf("2024-02-01")
rows.append(R(51, "NSTB", 20548, "NORTHERN STAR INVEST CORP II", "2024-02-01", "liquidation", "VALUE_FROZEN", 0.0, -r5,
    "信托分配 $10.447/公众股（登记日 2024-03-15，约 03-20 支付；1月末价10.49≈分配值）；2月持仓为固定分配请求权、无市场交易，价值不变：总收益=0。",
    conf="medium", cash=10.447, eff="2024-02-06", ltd="2024-02-06"))
# 6 LCA -> 现金结转
cp(52, "LCA", 21313, "LANDCADIA HOLDINGS IV INC", "2024-03-01", "2024-02-27", "2024-02-27", 10.56)
# 7 CPE -> APA 换股 (4月内生效)
r7 = rf("2024-04-01")
sr7 = 1.0425 * 31.44 / 35.76 - 1
rows.append(R(53, "CPE", 80926, "CALLON PETROLEUM CO DEL", "2024-04-01", "stock_swap", "SWAP_IN_MONTH", sr7, sr7 - r7,
    "2024-04-01生效：每股1.0425股APA；4月收益=1.0425*APA_0430收盘31.44/CPE_0328收盘35.76-1=%.6f（APA在面板内）" % sr7,
    ratio=1.0425, acq="APA", acq_perm=int(t2p["APA"]), eff="2024-04-01", ltd="2024-03-28"))
# 8 AEL -> MIXED 38.85 + 0.45464 BAM (BAM 不在面板，用新浪)
r8 = rf("2024-06-01")
s8 = 0.45464 * bam[bam_may31] / (38.85 + 0.45464 * bam[bam_may31])
sr8 = s8 * (bam_ret + r8)
ex8 = s8 * bam_ret - (1 - s8) * r8
rows.append(R(54, "AEL", 89946, "AMERICAN EQUITY INVT LIFE HLDG C", "2024-06-01", "mixed", "MIXED_EXT", sr8, ex8,
    "2024-05-02生效：每股$38.85现金+0.45464股BAM；6月股票部分权重=%.4f（BAM 5月末价%.4f），BAM 6月收益=%.5f（新浪日K线，BAM 5/30除息后6月无除息）；现金部分闲置" % (s8, bam[bam_may31], bam_ret),
    cash=38.85, ratio=0.45464, acq="BAM", eff="2024-05-02", ltd="2024-05-01",
    srcs=(src_map.get(54, "") + " | https://stock.finance.sina.com.cn/usstock (BAM 日K线)")))
# 9 SLCA -> 现金 8月内到账 (7/31收盘后停牌)
r9 = rf("2024-08-01")
sr9 = 15.50 / 15.49 - 1
rows.append(R(55, "SLCA", 13253, "U S SILICA HOLDINGS INC", "2024-08-01", "cash_merger", "CASH_IN_MONTH", sr9, sr9 - r9,
    "2024-07-31收盘后生效：每股$15.50现金于8月初到账；8月收益=15.50/7月末收盘15.49-1=%.6f" % sr9,
    cash=15.50, eff="2024-07-31", ltd="2024-07-31"))
# 10 NWLI -> 现金结转
cp(56, "NWLI", 56822, "NATIONAL WESTERN LIFE GROUP INC", "2024-08-01", "2024-07-09", "2024-07-08", 500.00)
# 11 SBOW -> MIXED_PRIOR 1.866 CRGY + 15.31
r11 = rf("2024-08-01")
crgy_jul = 12.23
s11 = 1.866 * crgy_jul / (15.31 + 1.866 * crgy_jul)
ex_crgy = -0.018497
sr11 = s11 * (ex_crgy + r11)
ex11 = s11 * ex_crgy - (1 - s11) * r11
rows.append(R(57, "SBOW", 66739, "SILVERBOW RESOURCES INC", "2024-08-01", "mixed", "MIXED_PRIOR", sr11, ex11,
    "2024-07-30生效：默认对价每股1.866股CRGY+$15.31现金（可选$38.00全现金受$4亿上限约束，此处按默认混合对价）；8月股票权重=%.4f，CRGY 8月超额=-1.85%%，现金部分闲置" % s11,
    conf="high", oq="存在$38.00全现金选择权（受上限约束），实际到账取决于股东选择与配比；本修复按默认混合对价。",
    cash=15.31, ratio=1.866, acq="CRGY", acq_perm=int(t2p["CRGY"]), eff="2024-07-30", ltd="2024-07-29"))
# 12 HIBB -> 现金结转
cp(58, "HIBB", 84084, "HIBBETT SPORTS INC", "2024-08-01", "2024-07-25", "2024-07-24", 87.50)
# 13 CNDA -> 停牌无交易
r13 = rf("2024-09-01")
rows.append(R(59, "CNDA", 22100, "CONCORD ACQUISITION CORP II", "2024-09-01", "other", "VALUE_FROZEN", 0.0, -r13,
    "2024-09-03起 NYSE American 停牌（10-11转OTCQX），Events.com 合并未完成、无对价；9月3-30日无交易，持仓价值未变：总收益=0。",
    conf="medium", eff="2024-09-03", ltd="2024-09-03"))
# 14 AAN -> 现金结转
cp(60, "AAN", 20064, "AARONS CO INC", "2024-11-01", "2024-10-03", "2024-10-02", 10.10)
# 15 MRO -> COP
swp(61, "MRO", 15069, "MARATHON OIL CORP", "2024-12-01", "2024-11-22", "2024-11-21", "COP", ratio=0.2550)
# 16 VSTO -> MIXED 25.75 + 1 GEAR
r16 = rf("2024-12-01")
s16 = 18.90 / (25.75 + 18.90)
ex_gear = 0.013797
sr16 = s16 * (ex_gear + r16)
ex16 = s16 * ex_gear - (1 - s16) * r16
rows.append(R(62, "VSTO", 15168, "VISTA OUTDOOR INC", "2024-12-01", "mixed", "MIXED_PRIOR", sr16, ex16,
    "2024-11-27生效：每股$25.75现金+1股Revelyst(GEAR)；12月股票权重=%.4f（GEAR 11月末价18.90），GEAR 12月超额=+1.38%%，现金部分闲置" % s16,
    cash=25.75, ratio=1.0, acq="GEAR", acq_perm=int(t2p["GEAR"]), eff="2024-11-27", ltd=None,
    oq="GEAR 于 2025-01-03 被 SVP 全现金收购，对 2024-12 持仓月无影响。"))

new_df = pd.DataFrame(rows)
old = pd.read_csv(BASE + r"\records.csv")
old_idx = set(old["index"].astype(int))
new_df = new_df[~new_df["index"].isin(old_idx)]
merged = pd.concat([old, new_df], ignore_index=True).sort_values("index")
merged.to_csv(BASE + r"\records.csv", index=False, encoding="utf-8-sig")
print("records.csv 总条数:", len(merged), "| 新增:", len(new_df))
print(new_df[["index","ticker","holding_month","rule","stock_return","stock_exret","status"]].to_string(index=False))
