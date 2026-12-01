# -*- coding: utf-8 -*-
"""写入 2021 批次 11 条 + CSPR 的修复记录（含完整取证链）。"""
import pandas as pd

BASE = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair"

def rf_of(hm):
    rfs = {"2021-02-01": 0.000045, "2021-05-01": 0.000005, "2021-09-01": 0.000033,
           "2021-10-01": 0.000037, "2021-12-01": 0.000067, "2022-02-01": 0.000028}
    return rfs[hm]

R = []
def add(idx, ticker, permno, name, hm, deal, rule, sr, ex, note, src, conf="high", oq="", cash=None, ratio=None, acq=None, acq_perm=None, eff=None, ltd=None):
    R.append(dict(index=idx, ticker=ticker, permno=permno, company_name=name, holding_month=hm,
                  feature_eom=pd.Timestamp(hm) - pd.Timedelta(days=1), deal_type=deal, rule=rule,
                  cash_per_share=cash, swap_ratio=ratio, acquirer_ticker=acq, acquirer_permno=acq_perm,
                  effective_date=eff, last_trading_day=ltd,
                  stock_return=round(sr, 9), stock_exret=round(ex, 9), rf=rf_of(hm),
                  calc_note=note, sources=src, confidence=conf, open_questions=oq, status="computed"))

# 1 WPX -> 0.5165 DVN, 生效 2021-01-07
add(0, "WPX", 13141, "WPX ENERGY INC", "2021-02-01", "stock_swap", "SWAP_PRIOR",
    0.308627, 0.308582,
    "换股已于2021-01-07生效：持仓=0.5165股DVN；2021-02收益=DVN当月总收益(0.308582+rf)。DVN二月超额收益来自面板permno 87137。",
    "https://www.sec.gov/Archives/edgar/data/876661/000087666121000020/ruleprovisionnotice.htm",
    eff="2021-01-07", ltd="2021-01-06", ratio=0.5165, acq="DVN", acq_perm=87137)

# 2 FIT -> $7.35 cash, 2021-01-14
add(1, "FIT", 15390, "FITBIT INC", "2021-02-01", "cash_merger", "CASH_PRIOR",
    0.0, -0.000045,
    "2021-01-14生效，每股$7.35现金已于1月到账（1月标签0.080836≈7.35/6.80-1已计入）；2021-02持仓为现金结转，总收益=0，超额=-rf。",
    "https://www.sec.gov/Archives/edgar/data/1447599/000119312521008670/d95819d8k.htm",
    eff="2021-01-14", ltd="2021-01-13", cash=7.35)

# 3 RNET -> 0.1845 VSAT, 2021-04-30
add(2, "RNET", 12494, "RIGNET INC", "2021-05-01", "stock_swap", "SWAP_PRIOR",
    0.026839, 0.026834,
    "每股换0.1845股Viasat(VSAT)，2021-04-30生效；2021-05收益=VSAT当月总收益（面板permno对应行ret_exc_lead1m=0.026834）。",
    "https://www.sec.gov/Archives/edgar/data/1162112/000119312521145409/d181117d8k.htm",
    eff="2021-04-30", ltd="2021-04-29", ratio=0.1845, acq="VSAT", acq_perm=None)

# 4 FPRX -> $38.00 cash, 2021-04-16
add(3, "FPRX", 14161, "FIVE PRIME THERAPEUTICS INC", "2021-05-01", "cash_merger", "CASH_PRIOR",
    0.0, -0.000005,
    "2021-04-16生效，每股$38现金（4月标签0.008746≈38/37.67-1已计入）；2021-05现金结转，总收益=0。",
    "https://www.sec.gov/Archives/edgar/data/1175505/000119312521118566/d153048d8k.htm",
    eff="2021-04-16", ltd="2021-04-15", cash=38.0)

# 5 MMAC -> $27.77 cash, 2021-08-13
add(4, "MMAC", 83827, "MMA CAPITAL HOLDINGS INC", "2021-09-01", "cash_merger", "CASH_PRIOR",
    0.0, -0.000033,
    "2021-08-13生效，每股$27.77现金（8月标签0.007571≈27.77/27.56-1已计入）；2021-09现金结转，总收益=0。注：队友清单原标注'现金和股票'，8-K确认纯现金。",
    "https://www.sec.gov/Archives/edgar/data/1003201/000110465921104715/tm2125050d1_8k.htm",
    eff="2021-08-13", ltd="2021-08-12", cash=27.77)

# 6 NWHM -> $9.00 cash, 2021-09-08
add(5, "NWHM", 14400, "NEW HOME CO INC", "2021-10-01", "cash_merger", "CASH_PRIOR",
    0.0, -0.000037,
    "2021-09-08生效，每股$9.00现金（9月标签0.003311≈9/8.97-1已计入）；2021-10现金结转，总收益=0。",
    "https://www.sec.gov/Archives/edgar/data/1574596/000119312521267372/d211443d8k.htm",
    eff="2021-09-08", ltd="2021-09-07", cash=9.0)

# 7 MAAC -> 1:1 ROIV, 2021-09-30
add(6, "MAAC", 20304, "MONTES ARCHIMEDES ACQ CORP", "2021-10-01", "stock_swap", "SWAP_EXT",
    -0.150802, -0.150839,
    "2021-09-30并入Roivant(ROIV)，1:1换股（8-K：PIPE股1:1转Common Share；面板9月标签9.35/9.95-1=-6.03%恰好等于ROIV首日收盘9.35，证实公开股亦1:1）。ROIV自2021-10-01起交易，10月收益=ROIV 10-29收盘7.94 / 9.35 - 1（新浪美股日K线，美元，不复权，当月无除权除息）。",
    "https://www.sec.gov/Archives/edgar/data/1819263/000110465921121429/tm2128608d2_8k.htm | https://stock.finance.sina.com.cn/usstock (ROIV 日K线)",
    eff="2021-09-30", ltd="2021-09-29", ratio=1.0, acq="ROIV")

# 8 CBB -> $15.50 cash, 2021-09-07
add(7, "CBB", 47677, "CINCINNATI BELL INC NEW", "2021-10-01", "cash_merger", "CASH_PRIOR",
    0.0, -0.000037,
    "2021-09-07生效，每股$15.50现金（9月标签0.000613≈15.5/15.49-1已计入）；2021-10现金结转，总收益=0。",
    "https://www.sec.gov/Archives/edgar/data/716133/000095015721000951/form8-k.htm",
    eff="2021-09-07", ltd="2021-09-03", cash=15.5)

# 9 SPRT -> 0.115 GREE, 2021-09-14
add(8, "SPRT", 88468, "SUPPORT COM INC", "2021-10-01", "stock_swap", "SWAP_PRIOR",
    0.064605, 0.064568,
    "每股换0.115股Greenidge(GREE)，2021-09-14生效；2021-10收益=GREE当月总收益（面板GREE行ret_exc_lead1m=0.064568）。",
    "https://www.sec.gov/Archives/edgar/data/1844971/000119312521274052/d185578dsc13da.htm",
    eff="2021-09-14", ltd="2021-09-13", ratio=0.115, acq="GREE")

# 10 FLXN -> $8.50 + CVR, 2021-11-19
add(9, "FLXN", 14457, "FLEXION THERAPEUTICS INC", "2021-12-01", "cash_merger", "CASH_PRIOR",
    0.0, -0.000067,
    "2021-11-19生效，每股$8.50现金+1份CVR（11月标签-0.081125≈8.5/9.25-1，CRSP按纯现金计入）；2021-12现金结转，总收益=0。",
    "https://www.sec.gov/Archives/edgar/data/1419600/000110465921141653/tm2133207d11_8k.htm",
    eff="2021-11-19", ltd="2021-11-18", cash=8.5,
    oq="CVR为非交易权证，2021-12无里程碑兑现，本修复按现金部分计；CVR后续价值需在报告中披露为未实现。", conf="high")

# 11 DDMX -> 1:1 CDRO, 2021-11-30
add(10, "DDMX", 20424, "DD3 ACQUISITION CORP II", "2021-12-01", "stock_swap", "SWAP_EXT",
    -0.252174, -0.252241,
    "2021-11-30完成与Codere Online业务合并，DD3股份1:1换Holdco普通股（面板11月标签-0.193431：9.98->8.05恰好等于CDRO首日收盘8.05，证实1:1）。CDRO自2021-12-01起交易，12月收益=6.02/8.05-1（新浪美股日K线，美元，不复权，当月无除权除息）。",
    "https://www.sec.gov/Archives/edgar/data/1828957/000182912621015613/codereonlineus_8k.htm | https://stock.finance.sina.com.cn/usstock (CDRO 日K线)",
    eff="2021-11-30", ltd="2021-11-29", ratio=1.0, acq="CDRO")

# 12 CSPR -> $6.90 cash, 2022-01-25
add(12, "CSPR", 19202, "CASPER SLEEP INC", "2022-02-01", "cash_merger", "CASH_PRIOR",
    0.0, -0.000028,
    "2022-01-25生效，每股$6.90现金（1月标签0.032890≈6.90/6.68-1已计入）；2022-02现金结转，总收益=0。",
    "https://www.sec.gov/Archives/edgar/data/1598674/000087666122000084/ruleprovisionnotice.htm",
    eff="2022-01-25", ltd="2022-01-24", cash=6.9)

df = pd.DataFrame(R)
out = BASE + r"\records.csv"
df.to_csv(out, index=False, encoding="utf-8-sig")
print(f"已写入 {out}：{len(df)} 条")
print(df[["index","ticker","holding_month","rule","stock_return","stock_exret"]].to_string(index=False))
