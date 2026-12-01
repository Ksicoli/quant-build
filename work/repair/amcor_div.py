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

# Amcor plc CIK
r = get("https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&company=Amcor+plc&type=&dateb=&owner=include&count=40&output=atom")
cik = None
if r:
    m = re.search(r"cik=(\d{7,10})", r.text)
    cik = int(m.group(1)) if m else None
    print("Amcor CIK:", cik)
if cik:
    r2 = get("https://data.sec.gov/submissions/CIK%010d.json" % cik)
    if r2:
        j = r2.json(); f = j["filings"]["recent"]
        print("=== Amcor 2025-03~06 文件 ===")
        for i in range(len(f["form"])):
            d = f["filingDate"][i]
            if "2025-03-01" <= d <= "2025-07-01" and f["form"][i] in ("6-K", "8-K"):
                acc = f["accessionNumber"][i]; doc = f["primaryDocument"][i]
                u = "https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (cik, acc.replace("-",""), doc)
                print(" ", d, f["form"][i], u)
                rr = get(u)
                if rr:
                    t = clean(rr.text)
                    for m in list(re.finditer(r"[^.]{0,200}(?:dividend|Dividend)[^.]{0,220}\.", t))[:3]:
                        s = m.group(0).strip()
                        if any(k in s.lower() for k in ["record", "ex", "pay", "date", "cent", "us$"]):
                            print("     *", s[:300])
