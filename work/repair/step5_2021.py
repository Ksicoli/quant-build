# -*- coding: utf-8 -*-
import re, json, requests
import pandas as pd

UA = {"User-Agent": "FinTechGroup-ECON1501 student@example.com"}
UA_S = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0", "Referer": "https://finance.sina.com.cn/"}

def fetch_sec(url):
    r = requests.get(url, headers=UA, timeout=30)
    t = re.sub(r"<[^>]+>", " ", r.text)
    for a, b in [("&#160;"," "),("&nbsp;"," "),("&#8220;",'"'),("&#8221;",'"'),("&ldquo;",'"'),("&rdquo;",'"'),("&#8217;","'"),("&rsquo;","'")]:
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t)

def sina_closes(sym, d1, d2):
    url = f"https://stock.finance.sina.com.cn/usstock/api/jsonp_v2.php/var%20_{sym}=/US_MinKService.getDailyK?symbol={sym}&___qn=3"
    r = requests.get(url, headers=UA_S, timeout=20)
    m = re.search(r"\((\[.*\])\)", r.text, re.S)
    bars = json.loads(m.group(1))
    return {b["d"]: float(b["c"]) for b in bars if d1 <= b["d"] <= d2}

# 1) MAAC 8-K 全部 conversion 句
t = fetch_sec("https://www.sec.gov/Archives/edgar/data/1819263/000110465921121429/tm2128608d2_8k.htm")
print("=== MAAC 8-K conversion 句 ===")
for m in re.finditer(r"[^.]{0,260}converted into[^.]{0,260}\.", t, re.I):
    print(" *", m.group(0).strip()[:520])

# 2) DDMX 8-K conversion 句
t2 = fetch_sec("https://www.sec.gov/Archives/edgar/data/1828957/000182912621015613/codereonlineus_8k.htm")
print("\n=== DDMX 8-K conversion 句 ===")
for m in re.finditer(r"[^.]{0,260}(?:converted into|exchange ratio|one ordinary)[^.]{0,260}\.", t2, re.I):
    print(" *", m.group(0).strip()[:520])

# 3) 面板关键行
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret","ret_exc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]

def show(permno, eoms, label):
    rows = pq[(pq.permno == permno) & (pq.eom.isin(pd.to_datetime(eoms)))]
    print(f"--- {label} ---")
    print(rows[["eom","prc","rf","ret_exc_lead1m"]].sort_values("eom").to_string(index=False))

show(20304, ["2021-08-31","2021-09-30","2021-10-31"], "MAAC(permno 20304)")
show(20424, ["2021-10-31","2021-11-30","2021-12-31"], "DDMX(permno 20424)")
show(83827, ["2021-06-30","2021-07-31","2021-08-31"], "MMAC(83827) 校验8月标签=27.77/7月末价-1")
show(14161, ["2021-02-28","2021-03-31","2021-04-30"], "FPRX(14161) 校验4月标签=38/3月末价-1")
show(14400, ["2021-07-31","2021-08-31","2021-09-30"], "NWHM(14400) 校验9月标签=9/8月末价-1")
show(47677, ["2021-07-31","2021-08-31","2021-09-30"], "CBB(47677) 校验9月标签=15.5/8月末价-1")
show(14457, ["2021-09-30","2021-10-31","2021-11-30"], "FLXN(14457) 校验11月标签=8.5/10月末价-1")

# 4) Sina 价格
print("\n=== Sina closes ===")
roiv = sina_closes("roiv", "2021-10-01", "2021-11-05")
print("ROIV 2021-10-01..10-29:", {k: v for k, v in roiv.items() if k <= "2021-10-29"})
cdro = sina_closes("cdro", "2021-12-01", "2022-01-10")
print("CDRO 2021-12:", {k: v for k, v in cdro.items() if k <= "2021-12-31"})
