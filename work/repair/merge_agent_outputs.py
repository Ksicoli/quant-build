# -*- coding: utf-8 -*-
"""合并各批次代理 JSON -> 计算修复值 -> 更新 records.csv。"""
import json, re, glob
from pathlib import Path
import pandas as pd
import requests

BASE = Path(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech")
REPAIR = BASE / "work" / "repair"
PQ = BASE / "chars_final_with_names.parquet"
UA_S = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0", "Referer": "https://finance.sina.com.cn/"}

def load_panel():
    pq = pd.read_parquet(PQ, columns=["permno","eom","ticker","prc","ret","ret_exc","ret_exc_lead1m"])
    pq["eom"] = pd.to_datetime(pq["eom"])
    pq["rf"] = pq["ret"] - pq["ret_exc"]
    return pq

def sina_closes(sym):
    url = "https://stock.finance.sina.com.cn/usstock/api/jsonp_v2.php/var%20_%s=/US_MinKService.getDailyK?symbol=%s&___qn=3" % (sym, sym)
    r = requests.get(url, headers=UA_S, timeout=20)
    m = re.search(r"\((\[.*\])\)", r.text, re.S)
    if not m:
        return None
    return {b["d"]: float(b["c"]) for b in json.loads(m.group(1))}

def main():
    pq = load_panel()
    rf_map = pq.groupby("eom")["rf"].median()
    ticker_perm = pq.sort_values("eom").drop_duplicates("ticker", keep="last")
    t2p = dict(zip(ticker_perm["ticker"], ticker_perm["permno"]))

    rows = []
    for f in glob.glob(str(REPAIR / "agent_out" / "batch_*.json")):
        data = json.loads(Path(f).read_text(encoding="utf-8"))
        rows.extend(data.get("entries", []))
    print("agent entries:", len(rows))

    out = []
    for e in rows:
        rec = dict(e)
        hm = pd.Timestamp(e["holding_month"])
        feom = hm - pd.Timedelta(days=1)
        permno = int(e["permno"])
        sub = pq[(pq.permno == permno) & (pq.eom == feom)]
        if sub.empty:
            rec["status"] = "pending"
            rec["open_questions"] = (e.get("open_questions") or "") + " [panel row missing]"
            out.append(rec)
            continue
        p0 = float(sub.iloc[0]["prc"])
        rf = float(rf_map[hm + pd.offsets.MonthEnd(0)])
        rec["feature_eom"] = feom
        rec["p0"] = p0
        rec["rf"] = rf

        dt = e.get("deal_type")
        conf = e.get("confidence", "low")
        eff = pd.Timestamp(e["effective_date"]) if e.get("effective_date") else pd.NaT
        cash = e.get("cash_per_share_usd")
        ratio = e.get("swap_ratio")
        acq = e.get("acquirer_ticker")
        before = (not pd.isna(eff)) and eff < hm
        in_month = (not pd.isna(eff)) and hm <= eff <= hm + pd.offsets.MonthEnd(0)

        try:
            if dt == "cash_merger" and cash is not None:
                if before:
                    rec.update(rule="CASH_PRIOR", stock_return=0.0, stock_exret=-rf,
                               calc_note="现金 $%s/股已于 %s 到账；持有月现金结转：总收益=0，超额=-rf" % (cash, e.get("effective_date")))
                elif in_month:
                    sr = cash / p0 - 1.0
                    rec.update(rule="CASH_IN_MONTH", stock_return=sr, stock_exret=sr - rf,
                               calc_note="现金 $%s/股于持有月内到账：%s/%.4f-1=%.6f" % (cash, cash, p0, sr))
                else:
                    rec.update(rule="CASH_UNKNOWN_TIMING", stock_return=None, stock_exret=None,
                               calc_note="生效日期不确定，无法判定现金到账月")
            elif dt == "stock_swap" and ratio and acq:
                if acq in t2p:
                    ap = int(t2p[acq])
                    sub2 = pq[(pq.permno == ap) & (pq.eom == feom)]
                    if sub2.empty or pd.isna(sub2.iloc[0]["ret_exc_lead1m"]):
                        rec.update(rule="SWAP_PRIOR", stock_return=None, stock_exret=None,
                                   calc_note="收购方 %s 在面板中无当月标签" % acq)
                    else:
                        ex = float(sub2.iloc[0]["ret_exc_lead1m"])
                        rec.update(rule="SWAP_PRIOR", acquirer_permno=ap, stock_return=ex + rf, stock_exret=ex,
                                   calc_note="换股已生效，持有月收益=收购方 %s 当月收益 %.6f" % (acq, ex + rf))
                else:
                    closes = sina_closes(acq.lower())
                    if not closes:
                        rec.update(rule="SWAP_EXT", stock_return=None, stock_exret=None,
                                   calc_note="收购方 %s 不在面板且新浪无数据" % acq)
                    else:
                        days = sorted(closes)
                        month_end = str((hm + pd.offsets.MonthEnd(0)).date())
                        prev_end = str(feom.date())
                        end_d = [d for d in days if d <= month_end]
                        start_d = [d for d in days if prev_end <= d <= month_end]
                        if end_d and start_d:
                            sr = closes[end_d[-1]] / closes[start_d[0]] - 1.0
                            rec.update(rule="SWAP_EXT", stock_return=sr, stock_exret=sr - rf,
                                       calc_note="收购方 %s 不在面板，新浪日K线：%s收%.4f / %s收%.4f - 1 = %.6f" % (acq, end_d[-1], closes[end_d[-1]], start_d[0], closes[start_d[0]], sr))
                        else:
                            rec.update(rule="SWAP_EXT", stock_return=None, stock_exret=None, calc_note="新浪无该月价格")
            elif dt in ("delisted_no_value", "liquidation", "bank_failure"):
                if cash is not None and cash > 0:
                    if before:
                        rec.update(rule="CASH_PRIOR", stock_return=0.0, stock_exret=-rf, calc_note="清算现金已到账，现金结转")
                    else:
                        sr = cash / p0 - 1.0
                        rec.update(rule="CASH_IN_MONTH", stock_return=sr, stock_exret=sr - rf, calc_note="清算每股返还 $%s" % cash)
                else:
                    rec.update(rule="WIPEOUT", stock_return=-1.0, stock_exret=-1.0 - rf, calc_note="股权清零：总收益=-1")
            else:
                rec.update(rule="PENDING", stock_return=None, stock_exret=None, calc_note="类型无法判定")
        except Exception as ex:
            rec.update(rule="PENDING", stock_return=None, stock_exret=None, calc_note="计算异常: %s" % ex)

        if rec.get("stock_exret") is None:
            rec["status"] = "pending"
        elif conf == "low":
            rec["status"] = "computed_low_conf"
        else:
            rec["status"] = "computed"
        out.append(rec)

    df = pd.DataFrame(out)
    out_csv = REPAIR / "agent_merged.csv"
    df.to_csv(out_csv, index=False, encoding="utf-8-sig")
    print(df.groupby(["status", "rule"]).size().to_string())
    print("saved:", out_csv)

if __name__ == "__main__":
    main()
