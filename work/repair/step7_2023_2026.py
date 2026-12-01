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

print("=== EDTX 8-K (清算/赎回) ===")
t = fetch_sec("https://www.sec.gov/Archives/edgar/data/1817153/000121390023068228/ea183670-f8k_edtechx2.htm")
print("len:", len(t))
for pat in [r"[^.]{0,260}(?:reverse|split|consolidat|redemption|per share)[^.]{0,260}\."]:
    for m in list(re.finditer(pat, t, re.I))[:10]:
        s = m.group(0).strip()
        if any(k in s.lower() for k in ["split", "redempt", "share", "consolidat"]):
            print(" *", s[:500])

print("\n=== 另一份 EDTX 8-K ===")
t2 = fetch_sec("https://www.sec.gov/Archives/edgar/data/1817153/000121390023052190/ea180859-8k_edtechx.htm")
print("len:", len(t2))
for m in list(re.finditer(r"[^.]{0,260}(?:reverse|split|consolidat|terminat|extension)[^.]{0,260}\.", t2, re.I))[:8]:
    s = m.group(0).strip()
    if any(k in s.lower() for k in ["split", "consolidat", "terminat", "extension", "reverse"]):
        print(" *", s[:450])

print("\n=== Sina BTE 2023-06 收盘 ===")
url = "https://stock.finance.sina.com.cn/usstock/api/jsonp_v2.php/var%20_bte=/US_MinKService.getDailyK?symbol=bte&___qn=3"
r = requests.get(url, headers=UA_S, timeout=20)
m = re.search(r"\((\[.*\])\)", r.text, re.S)
bars = json.loads(m.group(1))
closes = {b["d"]: float(b["c"]) for b in bars}
for d in ["2023-06-16", "2023-06-20", "2023-06-30", "2023-07-03", "2023-07-31"]:
    print("  BTE", d, "->", closes.get(d))

print("\n=== 面板：2026 收购方与目标行 ===")
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc","ret","ret_exc","ret_exc_lead1m"])
pq["eom"] = pd.to_datetime(pq["eom"])
pq["rf"] = pq["ret"] - pq["ret_exc"]
checks = [
  ("CRGY", "2025-12-31", "2026-02-28", "VTLE收购方"),
  ("SM", "2026-01-31", "2026-03-31", "CIVI收购方"),
  ("COMP", "2026-01-31", "2026-03-31", "HOUS收购方"),
  ("RYI", "2026-02-28", "2026-04-30", "ZEUS收购方"),
  ("FSUN", "2026-03-31", "2026-05-31", "FFWM收购方"),
  ("DVN", "2026-04-30", "2026-07-31", "CTRA收购方"),
  ("OCFC", "2026-05-31", "2026-08-31", "FFIC收购方"),
  ("PR", "2023-10-31", "2023-12-31", "ESTE收购方(11月末价已查)"),
]
for tk, s, e, label in checks:
    rows = pq[(pq.ticker == tk) & (pq.eom >= s) & (pq.eom <= e)].sort_values("eom")
    print("--- %s (%s) ---" % (tk, label))
    print(rows[["eom","prc","rf","ret_exc_lead1m"]].to_string(index=False) if len(rows) else "  not in panel")
