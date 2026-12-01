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

# SC: 正确 CIK 1527471 找完成 8-K
print("=== SC (CIK 1527471) 2022-01/02 文件 ===")
r = get("https://data.sec.gov/submissions/CIK0001527471.json")
if r:
    j = r.json(); f = j["filings"]["recent"]
    for i in range(len(f["form"])):
        d = f["filingDate"][i]
        if "2022-01-20" <= d <= "2022-02-15" and f["form"][i] in ("8-K","SC 13E3","SC14D9C","25-NSE","25"):
            acc = f["accessionNumber"][i]; doc = f["primaryDocument"][i]
            print(" ", d, f["form"][i], "https://www.sec.gov/Archives/edgar/data/1527471/%s/%s" % (acc.replace("-",""), doc))
else:
    print("  submissions 请求失败")

def sentences(url, pats, n=6):
    rr = get(url)
    if rr is None:
        print("  fetch fail:", url[-60:]); return
    t = clean(rr.text)
    for pat in pats:
        for m in list(re.finditer(pat, t, re.I))[:n]:
            s = m.group(0).strip()
            if any(k in s.lower() for k in ["cash", "per share", "price", "converted", "effective", "completed"]):
                print("  *", s[:340])

print("=== CMPI 完成 8-K ===")
sentences("https://www.sec.gov/Archives/edgar/data/1651431/000110465922066299/tm2217167d1_8k.htm",
          [r"[^.]{0,240}(?:per share|in cash|\$[0-9]+\.[0-9]{2})[^.]{0,240}\."])
print("=== LJPC 完成 8-K ===")
sentences("https://www.sec.gov/Archives/edgar/data/920465/000119312522226110/d399465d8k.htm",
          [r"[^.]{0,240}(?:per share|in cash|\$[0-9]+\.[0-9]{2})[^.]{0,240}\."])
print("=== SMED 完成 8-K ===")
sentences("https://www.sec.gov/Archives/edgar/data/898770/000114036122030856/brhc10041236_8k.htm",
          [r"[^.]{0,240}(?:per share|in cash|\$[0-9]+\.[0-9]{2})[^.]{0,240}\."])
print("=== SC Form 25 (25-NSE) ===")
r2 = get("https://data.sec.gov/submissions/CIK0001527471.json")
if r2:
    j = r2.json(); f = j["filings"]["recent"]
    for i in range(len(f["form"])):
        d = f["filingDate"][i]
        if "2022-01-25" <= d <= "2022-02-20" and f["form"][i] in ("25-NSE","25"):
            acc = f["accessionNumber"][i]; doc = f["primaryDocument"][i]
            u = "https://www.sec.gov/Archives/edgar/data/1527471/%s/%s" % (acc.replace("-",""), doc)
            print("  Form25:", u)
            sentences(u, [r"[^.]{0,260}(?:effective|suspended|exchanged|cash)[^.]{0,260}\."])
