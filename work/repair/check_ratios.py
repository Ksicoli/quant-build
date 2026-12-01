# -*- coding: utf-8 -*-
import pandas as pd
pq = pd.read_parquet(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet",
                     columns=["permno","eom","ticker","prc"])
pq["eom"] = pd.to_datetime(pq["eom"])
last = pq.sort_values("eom").drop_duplicates("ticker", keep="last")
t2p = dict(zip(last["ticker"], last["permno"]))

def prc_of(permno, eom_s):
    rows = pq[(pq.permno == permno) & (pq.eom == eom_s)]
    return float(rows.iloc[0]["prc"]) if len(rows) else None

# (目标permno, 缺口行eom, ratio, 收购方ticker, 收购方eom)
checks = [
    (13124, "2025-12-31", 1.9062, "CRGY", "2025-12-31", "VTLE"),
    (13116, "2026-01-31", 1.45, "SM", "2026-01-31", "CIVI"),
    (13622, "2026-01-31", 1.436, "COMP", "2026-01-31", "HOUS"),
    (80375, "2026-02-28", 1.7105, "RYI", "2026-02-28", "ZEUS"),
    (15064, "2026-03-31", 0.16083, "FSUN", "2026-03-31", "FFWM"),
    (76082, "2026-05-31", 0.70, "DVN", "2026-05-31", "CTRA"),
    (82573, "2026-06-30", 0.85, "OCFC", "2026-06-30", "FFIC"),
    (62341, "2023-08-31", 0.4638, "CVX", "2023-08-31", "PDCE"),
    (88343, "2023-11-30", 0.6569, "BANC", "2023-11-30", "PACW"),
    (17073, "2023-10-31", 1.446, "PR", "2023-10-31", "ESTE"),
    (13141, "2021-01-31", 0.5165, "DVN", "2021-01-31", "WPX"),
]
for tgt, eom_s, ratio, acq, acq_eom, label in checks:
    tp = prc_of(tgt, eom_s)
    ap = prc_of(t2p[acq], acq_eom)
    if tp is None or ap is None:
        print("%-6s 数据缺失" % label)
        continue
    implied = ratio * ap
    print("%-6s 目标最后价=%.4f  ratio*收购方价=%.4f  偏差=%+.2f%%" % (label, tp, implied, (implied/tp-1)*100))
