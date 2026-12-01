# -*- coding: utf-8 -*-
"""2022a 补齐：SC/VOLT/CMPI/CERN/LJPC/SMED 完成公告与对价取证。"""
import re, time, requests

UA = {"User-Agent": "FinTechGroup-ECON1501 student@example.com"}
def get(url, tries=3):
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=25)
            if r.status_code == 200:
                return r
        except Exception:
            pass
        time.sleep(2.5)
    return None
def clean(t):
    t = re.sub(r"<[^>]+>", " ", t)
    for a, b in [("&#160;"," "),("&nbsp;"," "),("&#8220;",'"'),("&#8221;",'"'),("&#8217;","'"),("&#8211;","-"),("&amp;","&")]:
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t)
def find_completion(cik, sdt, edt):
    r = get("https://data.sec.gov/submissions/CIK%010d.json" % cik)
    if r is None:
        return None
    j = r.json()
    f = j["filings"]["recent"]
    out = []
    for i in range(len(f["form"])):
        if sdt <= f["filingDate"][i] <= edt and f["form"][i] in ("8-K", "SC 13E3", "SC14D9C", "25-NSE", "25"):
            acc = f["accessionNumber"][i]
            doc = f["primaryDocument"][i]
            out.append((f["filingDate"][i], f["form"][i], "https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (cik, acc.replace("-", ""), doc)))
    return out

# SC: Santander Consumer CIK 1383094
print("=== SC completion docs (2022-01) ===")
for d, form, url in (find_completion(1383094, "2022-01-20", "2022-02-10") or []):
    print(" ", d, form, url)

# VOLT CIK 103872
print("=== VOLT docs (2022-04) ===")
for d, form, url in (find_completion(103872, "2022-04-01", "2022-05-10") or []):
    print(" ", d, form, url)

# CMPI Checkmate CIK 1651431 (Regeneron CIK 872589)
print("=== CMPI docs (2022-05) ===")
for d, form, url in (find_completion(1651431, "2022-04-20", "2022-06-10") or []):
    print(" ", d, form, url)

# CERN CIK 804753
print("=== CERN docs (2022-06) ===")
for d, form, url in (find_completion(804753, "2022-05-25", "2022-06-20") or []):
    print(" ", d, form, url)

# LJPC La Jolla CIK 920465; SMED Sharps CIK 898770
print("=== LJPC docs (2022-08) ===")
for d, form, url in (find_completion(920465, "2022-08-01", "2022-09-10") or []):
    print(" ", d, form, url)
print("=== SMED docs (2022-08) ===")
for d, form, url in (find_completion(898770, "2022-08-01", "2022-09-10") or []):
    print(" ", d, form, url)

# 抓 VOLT 8-K 完整句 ($6.00?)
t = clean(get("https://www.sec.gov/Archives/edgar/data/0000103872/000119312522117216/d329955d8k.htm").text)
for m in list(re.finditer(r"[^.]{0,200}at a purchase price of[^.]{0,120}\.", t, re.I))[:2]:
    print(" VOLT:", m.group(0).strip()[:320])
