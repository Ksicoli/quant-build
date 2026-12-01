# -*- coding: utf-8 -*-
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
def list_forms(cik, sdt, edt):
    r = get("https://data.sec.gov/submissions/CIK%010d.json" % cik)
    if r is None:
        return []
    j = r.json(); f = j["filings"]["recent"]; out = []
    for i in range(len(f["form"])):
        d = f["filingDate"][i]
        if sdt <= d <= edt and f["form"][i] in ("8-K","25-NSE","25","SC 13E3","SC14D9C","DEFM14A"):
            acc = f["accessionNumber"][i]; doc = f["primaryDocument"][i]
            out.append((d, f["form"][i], "https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (cik, acc.replace("-",""), doc)))
    return out
def grep(url, pats, n=8):
    rr = get(url)
    if rr is None:
        print("  fetch fail:", url[-50:]); return
    t = clean(rr.text)
    shown = 0
    for pat in pats:
        for m in list(re.finditer(pat, t, re.I))[:n]:
            s = m.group(0).strip()
            if any(k in s.lower() for k in ["cash", "per share", "price", "converted", "effective", "completed", "share of", "exchange ratio", "consideration"]):
                print("   *", s[:330]); shown += 1
        if shown >= n: break

jobs = [
  ("SCWX", 1468666, "2025-01-20", "2025-02-28"),
  ("BERY", 1378992, "2025-04-25", "2025-06-10"),
  ("ENFN", 1868912, "2025-04-20", "2025-06-10"),
  ("ATSG", 894081, "2025-04-20", "2025-06-10"),
  ("JWN", 72333, "2025-05-20", "2025-07-10"),
  ("LSEA", 1721386, "2025-04-01", "2025-08-10"),
]
for name, cik, sdt, edt in jobs:
    print("\n=== %s ===" % name)
    docs = list_forms(cik, sdt, edt)
    for d, form, url in docs[:6]:
        print(" ", d, form, url)
    # 抓完成 8-K / Form 25 的对价句
    for d, form, url in docs:
        if form in ("8-K",) and "2025" in d:
            grep(url, [r"[^.]{0,260}(?:per share|in cash|exchange ratio|converted into)[^.]{0,260}\."])
            break
    for d, form, url in docs:
        if form in ("25-NSE", "25"):
            grep(url, [r"[^.]{0,300}(?:effective|exchanged|suspended|cash)[^.]{0,300}\."])
            break
