# -*- coding: utf-8 -*-
import requests, json
UA = {"User-Agent": "FinTechGroup-ECON1501 student@example.com"}
url = "https://efts.sec.gov/LATEST/search-index?q=%22SC%22&forms=25&dateRange=custom&startdt=2020-08-01&enddt=2022-02-01"
r = requests.get(url, headers=UA, timeout=25)
print("HTTP", r.status_code)
j = r.json()
hits = j.get("hits", {}).get("hits", [])
print("hits:", len(hits))
for h in hits[:3]:
    print(json.dumps(h, ensure_ascii=False)[:800])
