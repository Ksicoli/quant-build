# -*- coding: utf-8 -*-
import re, requests

UA = {"User-Agent": "FinTechGroup-ECON1501 student@example.com"}
docs = {
 "RNET":  "https://www.sec.gov/Archives/edgar/data/1162112/000119312521145409/d181117d8k.htm",
 "FPRX":  "https://www.sec.gov/Archives/edgar/data/1175505/000119312521118566/d153048d8k.htm",
 "MMAC":  "https://www.sec.gov/Archives/edgar/data/1003201/000110465921104715/tm2125050d1_ex99-1.htm",
 "NWHM":  "https://www.sec.gov/Archives/edgar/data/1574596/000119312521267372/d211443d8k.htm",
 "CBB":   "https://www.sec.gov/Archives/edgar/data/716133/000095015721000951/form8-k.htm",
 "SPRT":  "https://www.sec.gov/Archives/edgar/data/1844971/000119312521274052/d185578dsc13da.htm",
 "FLXN":  "https://www.sec.gov/Archives/edgar/data/1419600/000110465921141653/tm2133207d11_8k.htm",
 "DDMX":  "https://www.sec.gov/Archives/edgar/data/1828957/000182912621015613/codereonlineus_8k.htm",
 "MAAC":  "https://www.nasdaqtrader.com/TraderNews.aspx?id=ECA2021-213",
}
pats = re.compile(r'(?i)(exchanged|converted|consideration|per share|cash of|ratio|effective|merger completed|received)', )

for name, url in docs.items():
    try:
        r = requests.get(url, headers=UA, timeout=30)
        text = r.text
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"&#160;|&nbsp;", " ", text)
        text = re.sub(r"&#8220;|&#8221;|&ldquo;|&rdquo;", '"', text)
        text = re.sub(r"\s+", " ", text)
        print("=" * 100)
        print(f"### {name}  HTTP {r.status_code}  len={len(text)}")
        # 找关键数字窗口
        for m in re.finditer(r"(?i)([^.]{0,200}(?:exchanged|converted)[^.]{0,260}\.)", text):
            s = m.group(1).strip()
            if any(k in s for k in ["cash", "share", "ratio", "received", "common stock"]):
                print(" *", s[:520])
        for m in re.finditer(r"(?i)([^.]{0,80}\$[0-9]+\.[0-9]{1,4}[^.]{0,180}\.)", text):
            s = m.group(1).strip()
            if any(k in s.lower() for k in ["per share", "cash", "consideration"]):
                print(" $", s[:420])
        if name == "MAAC":
            print("   (nasdaqtrader 页面全文前 600 字)")
            print("  ", text[:600])
    except Exception as e:
        print(f"### {name} ERR {e}")
