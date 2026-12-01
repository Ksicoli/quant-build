import re
from pathlib import Path
p = Path(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair\research_pipeline.py")
src = p.read_text(encoding="utf-8")

src = src.replace('''    # 1) Form 25
    hits = efts('"%s"' % tk, "25", sdt, edt)
    for h in hits[:4]:
        s = h["_source"]
        if tk.lower() in (" ".join(s.get("display_names", [])).lower()):
            text, url = doc_of(h)''',
'''    # 1) Form 25（按公司名检索，再按 ticker 兜底）
    short = " ".join([w for w in co.replace(",", " ").split() if w.upper() not in ("INC", "CORP", "CORPORATION", "CO", "COMPANY", "HOLDINGS", "HLDGS", "USA")][:3])
    hits = efts('"%s"' % short, "25", sdt, edt) or efts('"%s"' % tk, "25", sdt, edt)
    for h in hits[:4]:
        s = h["_source"]
        disp = " ".join(s.get("display_names", [])).lower()
        if tk.lower() in disp or short.split()[0].lower() in disp:
            text, url = doc_of(h)''')

src = src.replace('''    # 2) 8-K
    hits8 = efts('"%s"' % tk, "8-K", sdt, edt)
    shown = 0
    for h in hits8[:8]:
        s = h["_source"]
        if tk.lower() not in (" ".join(s.get("display_names", [])).lower()):
            continue''',
'''    # 2) 8-K（公司名检索）
    hits8 = efts('"%s"' % short, "8-K", sdt, edt) or efts('"%s"' % tk, "8-K", sdt, edt)
    shown = 0
    for h in hits8[:8]:
        s = h["_source"]
        if tk.lower() not in (" ".join(s.get("display_names", [])).lower()) and short.split()[0].lower() not in (" ".join(s.get("display_names", [])).lower()):
            continue''')

src = src.replace('''def doc_of(hit):
    s = hit["_source"]
    cik = s["ciks"][0]''',
'''def doc_of(hit):
    s = hit["_source"]
    if "_id" not in hit or not hit["_id"]:
        return ("", "")
    cik = s["ciks"][0]''')

p.write_text(src, encoding="utf-8")
print("patched pipeline")
