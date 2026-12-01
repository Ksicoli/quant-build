# -*- coding: utf-8 -*-
"""修复引擎：基于 parquet 内部数据 + 外部取证结果，计算 91 条缺口收益。

规则（每类都有明确的经济含义与文档要求）：
- CASH_PRIOR    : 并购在持有月开始前已生效、现金已到账 -> 持仓为现金结转，持有月总收益=0，超额收益=-rf。
- CASH_IN_MONTH : 现金在持有月内到账 -> stock_return = cash / 月初价 - 1。
- SWAP_PRIOR    : 换股在持有月开始前已完成 -> 持仓已变为收购方股票，持有月收益=收购方当月总收益。
- SWAP_IN_MONTH : 换股在持有月内完成 -> stock_return = ratio * 收购方月末价 / 月初价 - 1。
- MIXED_PRIOR   : 现金+股票混合对价，持有月前已交割 -> 按结转日权重(近似用上月末价)加权。
- MIXED_IN_MONTH: 现金+股票混合对价，持有月内交割 -> (cash + ratio*收购方月末价)/月初价 - 1。
- WIPEOUT       : 股权清零（银行倒闭/清算）-> stock_return = -1。
"""
import json
import pandas as pd
import numpy as np
from pathlib import Path

BASE = Path(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech")
PQ_PATH = BASE / "chars_final_with_names.parquet"
COLS = ["permno", "date", "eom", "ticker", "company_name", "prc", "me", "ret", "ret_exc", "ret_exc_lead1m"]


class Panel:
    def __init__(self):
        self.pq = pd.read_parquet(PQ_PATH, columns=COLS)
        self.pq["eom"] = pd.to_datetime(self.pq["eom"])
        self.pq["date"] = pd.to_datetime(self.pq["date"])
        self.pq["rf"] = self.pq["ret"] - self.pq["ret_exc"]
        self.rf_map = self.pq.groupby("eom")["rf"].median()
        last = self.pq.sort_values("eom").drop_duplicates(subset=["ticker"], keep="last")
        self.ticker_permno = {str(k): int(v) for k, v in zip(last["ticker"], last["permno"])}

    def rf_of(self, holding_month: pd.Timestamp) -> float:
        eom = holding_month + pd.offsets.MonthEnd(0)
        return float(self.rf_map[eom])

    def row_at(self, permno: int, eom: pd.Timestamp) -> pd.Series:
        rows = self.pq[(self.pq["permno"] == permno) & (self.pq["eom"] == eom)]
        if rows.empty:
            raise KeyError(f"panel 中没有 (permno={permno}, eom={eom}) 的行")
        return rows.iloc[0]

    def start_price(self, permno: int, holding_month: pd.Timestamp) -> float:
        eom = holding_month - pd.Timedelta(days=1)
        return float(self.row_at(permno, eom)["prc"])

    def excess_of(self, permno: int, holding_month: pd.Timestamp):
        """某 permno 在持有月的超额收益（其 eom=持有月月初-1 行的 ret_exc_lead1m）。"""
        eom = holding_month - pd.Timedelta(days=1)
        v = self.row_at(permno, eom)["ret_exc_lead1m"]
        return None if pd.isna(v) else float(v)

    def price_eom_of(self, permno: int, holding_month: pd.Timestamp) -> float:
        """某 permno 在持有月月末的价格（prc at eom=持有月末）。"""
        eom = holding_month + pd.offsets.MonthEnd(0)
        return float(self.row_at(permno, eom)["prc"])


def compute_repair(panel: Panel, rec: dict) -> dict:
    hm = pd.Timestamp(rec["holding_month"])
    permno = int(rec["permno"])
    rf = panel.rf_of(hm)
    rule = rec["rule"]
    out = {"rule": rule, "rf": rf}
    p0 = None

    if rule == "CASH_PRIOR":
        out["stock_return"] = 0.0
        out["stock_exret"] = -rf
        out["calc_note"] = "现金已在上月到账，持有月现金结转：总收益=0，超额收益=-rf"

    elif rule == "CASH_IN_MONTH":
        cash = float(rec["cash_per_share"])
        p0 = panel.start_price(permno, hm)
        out["stock_return"] = cash / p0 - 1.0
        out["stock_exret"] = out["stock_return"] - rf
        out["calc_note"] = f"cash={cash}/p0={p0:.4f} -> {out['stock_return']:.6f}"

    elif rule == "SWAP_PRIOR":
        at = rec["acquirer_ticker"]
        ap = panel.ticker_permno[at]
        out["acquirer_permno"] = ap
        ex = panel.excess_of(ap, hm)
        if ex is None:
            out["stock_return"] = None
            out["stock_exret"] = None
            out["calc_note"] = f"收购方 {at} 当月标签也缺失，待人工"
        else:
            out["stock_return"] = ex + rf
            out["stock_exret"] = ex
            out["calc_note"] = f"换股已生效，持有月收益=收购方 {at} 当月收益 {out['stock_return']:.6f}"

    elif rule == "SWAP_IN_MONTH":
        ratio = float(rec["swap_ratio"])
        at = rec["acquirer_ticker"]
        ap = panel.ticker_permno[at]
        p0 = panel.start_price(permno, hm)
        p1 = panel.price_eom_of(ap, hm)
        out["stock_return"] = ratio * p1 / p0 - 1.0
        out["stock_exret"] = out["stock_return"] - rf
        out["calc_note"] = f"ratio={ratio}*acq_p1={p1:.4f}/p0={p0:.4f} -> {out['stock_return']:.6f}"

    elif rule == "MIXED_PRIOR":
        cash = float(rec["cash_per_share"] or 0.0)
        ratio = float(rec["swap_ratio"] or 0.0)
        at = rec["acquirer_ticker"]
        ap = panel.ticker_permno[at]
        ex = panel.excess_of(ap, hm)
        # 结转日权重近似：股票价值按收购方上月末价计
        acq_p = panel.start_price(ap, hm)
        stock_val = ratio * acq_p
        total_val = cash + stock_val
        if ex is None:
            out["stock_return"] = None
            out["stock_exret"] = None
            out["calc_note"] = "收购方当月标签缺失，待人工"
        else:
            out["stock_return"] = (stock_val / total_val) * (ex + rf)
            out["stock_exret"] = (stock_val / total_val) * ex - (cash / total_val) * rf
            out["calc_note"] = f"stock部分权重={stock_val/total_val:.4f}，现金部分闲置"

    elif rule == "MIXED_IN_MONTH":
        cash = float(rec["cash_per_share"] or 0.0)
        ratio = float(rec["swap_ratio"] or 0.0)
        at = rec["acquirer_ticker"]
        ap = panel.ticker_permno[at]
        p0 = panel.start_price(permno, hm)
        p1 = panel.price_eom_of(ap, hm)
        out["stock_return"] = (cash + ratio * p1) / p0 - 1.0
        out["stock_exret"] = out["stock_return"] - rf
        out["calc_note"] = f"(cash={cash}+ratio={ratio}*p1={p1:.4f})/p0={p0:.4f} -> {out['stock_return']:.6f}"

    elif rule == "WIPEOUT":
        out["stock_return"] = -1.0
        out["stock_exret"] = -1.0 - rf
        out["calc_note"] = "股权清零：总收益=-1"

    else:
        raise ValueError(f"未知规则 {rule}")

    return out


if __name__ == "__main__":
    panel = Panel()
    pilots = [
        {"index": 0, "ticker": "WPX", "permno": 13141, "holding_month": "2021-02-01", "rule": "SWAP_PRIOR",
         "acquirer_ticker": "DVN", "swap_ratio": 0.5165},
        {"index": 1, "ticker": "FIT", "permno": 15390, "holding_month": "2021-02-01", "rule": "CASH_PRIOR",
         "cash_per_share": 7.35},
        {"index": 12, "ticker": "CSPR", "permno": 19202, "holding_month": "2022-02-01", "rule": "CASH_PRIOR",
         "cash_per_share": 6.90},
    ]
    for p in pilots:
        r = compute_repair(panel, p)
        print(json.dumps({**p, **r}, ensure_ascii=False, default=str))
