# -*- coding: utf-8 -*-
from pathlib import Path
p = Path(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair\calc_2023_2026.py")
src = p.read_text(encoding="utf-8")

src = src.replace('''rf_map = pq.groupby("eom")["rf"].median()''',
'''rf_map = pq.groupby("eom")["rf"].median()
t2p = pq.sort_values("eom").drop_duplicates("ticker", keep="last").set_index("ticker")["permno"].to_dict()''')

src = src.replace('''def swap_prior(idx, tk, p, name, hm, eff, ltd, acq, ap, conf="high", oq="", ratio=None):
    ex = float(pq[(pq.permno == ap) & (pq.eom == pd.Timestamp(hm) - pd.Timedelta(days=1))].iloc[0]["ret_exc_lead1m"])''',
'''def swap_prior(idx, tk, p, name, hm, eff, ltd, acq, conf="high", oq="", ratio=None):
    ap = int(t2p[acq])
    ex = float(pq[(pq.permno == ap) & (pq.eom == pd.Timestamp(hm) - pd.Timedelta(days=1))].iloc[0]["ret_exc_lead1m"])''')

src = src.replace('", None, ratio=', '", ratio=')
p.write_text(src, encoding="utf-8")
print("patched swap_prior + ticker map")
