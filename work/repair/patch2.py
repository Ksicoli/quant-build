# -*- coding: utf-8 -*-
from pathlib import Path
p = Path(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair\research_pipeline.py")
src = p.read_text(encoding="utf-8")
src = src.replace('fname = s["_id"].split(":")[-1]', 'fname = hit["_id"].split(":")[-1]')
p.write_text(src, encoding="utf-8")
print("fixed _id bug")
