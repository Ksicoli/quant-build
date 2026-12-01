# -*- coding: utf-8 -*-
"""EDGAR 半自动取证管线：efs 检索 -> Form25/8-K 抓取 -> 证据句提取 -> 输出 evidence_<batch>.json（增量写盘）。"""
import re, json, time, requests
from pathlib import Path

UA = {"User-Agent": "FinTechGroup-ECON1501 student@example.com"}
BASE = Path(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair")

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

def clean_html(t):
    t = re.sub(r"<[^>]+>", " ", t)
    for a, b in [("&#160;"," "),("&nbsp;"," "),("&#8220;",'"'),("&#8221;",'"'),("&ldquo;",'"'),("&rdquo;",'"'),
                 ("&#8217;","'"),("&rsquo;","'"),("&#8211;","-"),("&#8212;","--"),("&#167;","Sec."),("&amp;","&")]:
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t)

def efts(q, forms, sdt, edt):
    url = ("https://efts.sec.gov/LATEST/search-index?q=%s&forms=%s&dateRange=custom&startdt=%s&enddt=%s"
           % (requests.utils.quote(q), forms, sdt, edt))
    r = get(url)
    if r is None:
        return []
    try:
        return r.json().get("hits", {}).get("hits", [])
    except Exception:
        return []

def doc_of(hit):
    s = hit["_source"]
    if "_id" not in hit or not hit["_id"]:
        return ("", "")
    cik = s["ciks"][0]
    adsh = s["adsh"].replace("-", "")
    fname = hit["_id"].split(":")[-1]
    url = "https://www.sec.gov/Archives/edgar/data/%s/%s/%s" % (cik, adsh, fname)
    r = get(url)
    return (clean_html(r.text), url) if r is not None else ("", url)

def sentences(text, kws, w=420):
    out = []
    for m in re.finditer(r"[^.]{0,%d}(?:%s)[^.]{0,%d}\." % (w // 2, kws, w // 2), text, re.I):
        s = m.group(0).strip()
        if any(k in s.lower() for k in ["cash", "share", "ratio", "exchang", "convert", "effective", "suspend", "merger", "tender", "delist", "acquire", "per "] + kws.split("|")):
            out.append(s[:640])
    return out

import sys
BATCHES = {
 "2022a": [
  (11, "SC", "SANTANDER CONSUMER USA HLDGS INC", 14414, "2022-02-01"),
  (13, "APR", "APRIA INC", 20568, "2022-04-01"),
  (14, "VOLT", "VOLT INFORMATION SCIENCES INC", 81190, "2022-05-01"),
  (15, "CMPI", "CHECKMATE PHARMACEUTICALS INC", 19622, "2022-06-01"),
  (16, "CERN", "CERNER CORP", 10909, "2022-07-01"),
  (17, "SAFM", "SANDERSON FARMS INC", 11343, "2022-08-01"),
  (18, "LJPC", "LA JOLLA PHARMACEUTICAL CO", 80640, "2022-09-01"),
  (19, "SMED", "SHARPS COMPLIANCE CORP", 92935, "2022-09-01"),
 ],
 "2025a": [
  (63, "SCWX", "SECUREWORKS CORP", 16020, "2025-02-01"),
  (64, "BERY", "BERRY GLOBAL GROUP INC", 13604, "2025-05-01"),
  (65, "ENFN", "ENFUSION INC", 22086, "2025-05-01"),
  (66, "ATSG", "AIR TRANSPORT SERVICES GROUP INC", 90716, "2025-05-01"),
  (67, "JWN", "NORDSTROM INC", 57817, "2025-06-01"),
  (68, "AGS", "PLAYAGS INC", 17252, "2025-07-01"),
  (69, "LSEA", "LANDSEA HOMES CORP", 17890, "2025-07-01"),
 ],
}
BATCH = sys.argv[1] if len(sys.argv) > 1 else "2022a"
entries = BATCHES[BATCH]

out_path = BASE / ("evidence_%s.json" % BATCH)
if out_path.exists():
    results = json.loads(out_path.read_text(encoding="utf-8"))
else:
    results = []
done_idx = {r["index"] for r in results}

for idx, tk, co, perm, hm in entries:
    if idx in done_idx:
        continue
    hmts = pd_ts = None
    import pandas as pd
    hmts = pd.Timestamp(hm)
    sdt = (hmts - pd.DateOffset(months=18)).strftime("%Y-%m-%d")
    edt = hmts.strftime("%Y-%m-%d")
    rec = {"index": idx, "ticker": tk, "company_name": co, "permno": perm, "holding_month": hm,
           "form25": [], "k8": [], "docs": []}
    print("=" * 100)
    print("[%d] %s (%s) 持有月 %s" % (idx, tk, co, hm))

    # 1) Form 25（按公司名检索，再按 ticker 兜底）
    short = " ".join([w for w in co.replace(",", " ").split() if w.upper() not in ("INC", "CORP", "CORPORATION", "CO", "COMPANY", "HOLDINGS", "HLDGS", "USA")][:3])
    hits = efts('"%s"' % short, "25", sdt, edt) or efts('"%s"' % tk, "25", sdt, edt)
    for h in hits[:4]:
        s = h["_source"]
        disp = " ".join(s.get("display_names", [])).lower()
        if tk.lower() in disp or short.split()[0].lower() in disp:
            text, url = doc_of(h)
            ev = sentences(text, r"\$|exchanged|effective|suspend")
            rec["form25"].append({"url": url, "date": s["file_date"], "evidence": ev[:6]})
            print("  [25] %s (%s)" % (url, s["file_date"]))
            for e in ev[:5]:
                print("      ", e[:300])
            time.sleep(1.2)

    # 2) 8-K（公司名检索）
    hits8 = efts('"%s"' % short, "8-K", sdt, edt) or efts('"%s"' % tk, "8-K", sdt, edt)
    shown = 0
    for h in hits8[:8]:
        s = h["_source"]
        if tk.lower() not in (" ".join(s.get("display_names", [])).lower()) and short.split()[0].lower() not in (" ".join(s.get("display_names", [])).lower()):
            continue
        text, url = doc_of(h)
        ev = sentences(text, r"merger|tender offer|completed|per share|cash|exchange ratio|effective time")
        if ev:
            rec["k8"].append({"url": url, "date": s["file_date"], "evidence": ev[:6]})
            print("  [8K] %s (%s)" % (url, s["file_date"]))
            for e in ev[:6]:
                print("      ", e[:300])
            shown += 1
        time.sleep(1.2)
        if shown >= 3:
            break

    rec["searched"] = True
    results.append(rec)
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    time.sleep(1.5)

print("\nSAVED:", out_path, "| entries:", len(results))
