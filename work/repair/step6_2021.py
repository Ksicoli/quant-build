# -*- coding: utf-8 -*-
import re, requests

UA = {"User-Agent": "FinTechGroup-ECON1501 student@example.com"}
def fetch(url):
    r = requests.get(url, headers=UA, timeout=30)
    t = re.sub(r"<[^>]+>", " ", r.text)
    for a, b in [("&#160;"," "),("&nbsp;"," "),("&#8220;",'"'),("&#8221;",'"'),("&ldquo;",'"'),("&rdquo;",'"'),("&#8217;","'"),("&rsquo;","'")]:
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t)

t = fetch("https://www.sec.gov/Archives/edgar/data/1819263/000110465921121429/tm2128608d2_8k.htm")
print("=== MAAC: Class A issued and outstanding ===")
for m in re.finditer(r"[^.]{0,320}Class A common stock issued and outstanding[^.]{0,320}\.", t, re.I):
    print(" *", m.group(0).strip()[:650])

t2 = fetch("https://www.sec.gov/Archives/edgar/data/1828957/000182912621015613/codereonlineus_8k.htm")
print("\n=== DDMX: Holdco exchange 完整句 ===")
for m in re.finditer(r"[^.]{0,380}(?:Holdco|ordinary shares)[^.]{0,380}\.", t2, re.I):
    s = m.group(0).strip()
    if any(k in s for k in ["exchange", "contributed", "share", "Share", "converted", "ratio"]):
        print(" *", s[:700])
