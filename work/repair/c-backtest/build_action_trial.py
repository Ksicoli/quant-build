"""Build a conservative opt-in action input from the local source audit."""

import argparse
import json
from pathlib import Path

import pandas as pd


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "sec_corporate_actions_review.json"
SETTLEMENT_REVIEW = HERE / "reviewed_settlements.json"

# Use exchange-confirmed before-open stops and trading through formation close.
EXCHANGE_DATES = {
    12494: ("2021-06-01", "https://www.nasdaqtrader.com/TraderNews.aspx?id=ECA2021-68"),
    14414: ("2022-02-01", "https://www.sec.gov/Archives/edgar/data/876661/000087666122000106/ruleprovisionnotice.htm"),
    19622: ("2022-06-01", "https://newsroom.regeneron.com/node/26731/pdf#page=1"),
    20304: ("2021-11-01", "https://www.nasdaqtrader.com/TraderNews.aspx?id=ECA2021-213"),
}
EXTERNAL_STOCK_MARKS = {
    # Both mergers exchanged one successor share for each old share.
    20304: ("ROIV", 7.94, "https://www.financecharts.com/stocks/ROIV/summary/market-cap"),
    20424: ("CDRO", 6.02, "https://www.digrin.com/stocks/detail/CDRO/price"),
}
# Reviewed departures from an exchange. An announced and verified sale is
# optional because an immediate suspension may leave no executable exit.
VENUE_EXITS = {
    86593: {
        "unavailable_on": "2022-10-07",
        "source": "https://gab-corporate-filings.s3.us-east-2.amazonaws.com/GAMI_2023_OTC_Annual_Report.pdf#page=4",
        "planned_sale": {
            "announced_on": "2022-09-16",
            "notice": "https://www.sec.gov/Archives/edgar/data/1060349/000106034922000039/gbl8k091622.htm",
            "trade_date": "2022-10-06",
            "price": 14.78,
            "price_source": "https://chartexchange.com/symbol/nyse-gbl/historical/",
        },
    },
    20548: {
        "unavailable_on": "2024-01-29",
        "source": "https://www.sec.gov/Archives/edgar/data/1834518/000114331324000016/ruleprovisionnotice.htm",
    },
    22100: {
        "unavailable_on": "2024-09-03",
        "source": "https://www.sec.gov/Archives/edgar/data/1851959/000110465924096359/tm2423221d1_8k.htm",
    },
}
SIMPLE_MERGERS = {"cash", "stock", "mixed", "cash_dividends", "cash_cvr", "election"}


def venue_exit_event(row, review, formations):
    unavailable = pd.Timestamp(review["unavailable_on"])
    sale = review.get("planned_sale")
    first_unbuyable_close = unavailable
    positions = None
    pricing = None
    if sale:
        trade_date = pd.Timestamp(sale["trade_date"])
        if not pd.Timestamp(sale["announced_on"]) < trade_date < unavailable or sale["price"] <= 0:
            raise ValueError(f"Invalid advance-announced exit for {row['ticker']}.")
        first_unbuyable_close = trade_date
        positions = [{"permno": None, "usd_per_old_share": sale["price"]}]
        pricing = f"Last exchange close on {sale['trade_date']}. {sale['price_source']}"
    future = formations[formations.ge(first_unbuyable_close)]
    if future.empty:
        return None
    return {"permno": row["permno"], "ticker": row["ticker"],
            "first_ineligible_month": future.index[0].strftime("%Y-%m-%d"),
            "positions": positions, "source": review["source"], "pricing": pricing,
            "exchange_sale": bool(sale), "sale_evidence": sale}


def portfolio_event(row, audit, quotes, formations):
    permno, kind = row["permno"], row["event_type"]
    effective = row["effective_date"]
    if not effective or kind not in SIMPLE_MERGERS and not row.get("confirmed_liquidation"):
        return None
    stop = row["primary_market_stop_date"]
    source = row["source"]
    if permno in EXCHANGE_DATES:
        first, source = EXCHANGE_DATES[permno]
        first = pd.Timestamp(first)
    else:
        terminal = pd.Timestamp(max(effective, stop or effective))
        # A recorded event date alone does not establish intraday execution.
        if terminal in set(formations) and not row.get("stop_before_open") and terminal == pd.Timestamp(effective):
            return None
        future = formations.ge(terminal) if row.get("stop_before_open") else formations.gt(terminal)
        if not future.any():
            return None
        first = formations.loc[future].index[0]

    month = (first.to_period("M") - 1).strftime("%Y-%m")
    comparable = audit["账目比对"] == "对价简算与课程收益吻合"
    positions = None
    pricing = None
    if kind == "cash" and comparable and month == effective[:7]:
        positions = [{"permno": None, "usd_per_old_share": row["cash_usd_per_old_share"]}]
        pricing = "Fixed cash consideration also reconciles with the course return."
    elif permno == 13141:
        positions = [{"permno": 87137, "usd_per_old_share": round(0.5165 * 16.46, 8)}]
        pricing = "DVN January 29 close of 16.46 in course panel. Recognize successor at month end."
    elif permno in EXTERNAL_STOCK_MARKS:
        ticker, close, price_source = EXTERNAL_STOCK_MARKS[permno]
        positions = [{"ticker": ticker, "usd_per_old_share": close}]
        pricing = f"{ticker} {month} month-end close of {close:g}. {price_source}"
    elif permno in {12494, 84734} or comparable and kind in {"stock", "mixed"} and month == effective[:7]:
        rows = quotes.loc[quotes["month"].eq(month) & quotes["ticker"].eq(row["successor_ticker"])]
        if len(rows) == 1:
            price = rows.iloc[0]
            positions = [{"permno": int(price.permno), "usd_per_old_share": float(price.prc) * row["successor_shares_per_old_share"]}]
            if row["cash_usd_per_old_share"]:
                positions.append({"permno": None, "usd_per_old_share": row["cash_usd_per_old_share"]})
            pricing = f"{row['successor_ticker']} closes at {price.prc:g} on {price.date} in course panel."
    return {"permno": permno, "ticker": row["ticker"], "first_ineligible_month": first.strftime("%Y-%m-%d"),
            "positions": positions, "source": source, "pricing": pricing}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True, help="Root of the local course workspace")
    parser.add_argument("--output", type=Path, required=True, help="File path for the generated settlement records")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--exchange-only", action="store_true", help="Include reviewed exchange departures.")
    mode.add_argument("--cash-sensitivity", action="store_true", help="Use explicitly documented cash estimates in an independent trial.")
    mode.add_argument("--estimated-68-months", action="store_true", help="Also apply documented estimates for delayed sales.")
    args = parser.parse_args()
    estimates = args.cash_sensitivity or args.estimated_68_months
    exchange_only = args.exchange_only or estimates
    data = args.workspace / "local-data"
    output = args.output
    audit = pd.read_csv(args.workspace / "outputs/sec-gap-pilot/sec-corporate-actions-audit.csv").set_index("PERMNO")
    source = json.loads(SOURCE.read_text(encoding="utf-8-sig"))
    p = pd.read_parquet(data / "c-backtest/team-oos-moxc-pilot/predictions.parquet", columns=["date", "feature_date"])
    formations = p.groupby("date")["feature_date"].max()
    quotes = pd.read_parquet(data / "chars_final_with_names.parquet", columns=["eom", "date", "permno", "ticker", "prc"])
    quotes = quotes.loc[quotes["prc"].gt(0)].copy()
    quotes["month"] = pd.to_datetime(quotes["eom"]).dt.strftime("%Y-%m")
    actions = []
    for row in source:
        review = VENUE_EXITS.get(row["permno"]) if exchange_only else None
        if review:
            event = venue_exit_event(row, review, formations)
        else:
            event = portfolio_event(row, audit.loc[row["permno"]], quotes, formations)
        if event is not None:
            actions.append(event)
    if exchange_only:
        reviewed = json.loads(SETTLEMENT_REVIEW.read_text(encoding="utf-8"))
        if estimates:
            for event in reviewed:
                if "scenario_cash_usd_per_old_share" in event and event["positions"] is None:
                    event["positions"] = [{"permno": None, "usd_per_old_share": event["scenario_cash_usd_per_old_share"]}]
                    event["status"] = "cash_sensitivity"
                if args.estimated_68_months and "scenario_delayed_sale" in event and event["positions"] is None:
                    sale = event["scenario_delayed_sale"]
                    first = pd.Timestamp(event["first_ineligible_month"])
                    if not (first - pd.DateOffset(months=1) <= pd.Timestamp(sale["mark_date"]) <= formations.loc[first]):
                        raise ValueError(f"Invalid pre-sale valuation date for {event['ticker']}.")
                    event["positions"] = [{"ticker": sale["ticker"], "usd_per_old_share": sale["mark_usd_per_old_share"]}]
                    event["delayed_sale"] = sale
                    event["status"] = "estimated_mark_and_delayed_sale"
        reviewed_ids = {event["permno"] for event in reviewed}
        actions = [event for event in actions if event["permno"] not in reviewed_ids]
        actions.extend(reviewed)
    # ADMS first appeared as a missing outcome after rebuilding the portfolios.
    actions.append({"permno": 14589, "ticker": "ADMS", "first_ineligible_month": "2021-12-01",
                    "positions": None, "source": "https://www.nasdaqtrader.com/TraderNews.aspx?id=eca2021-259",
                    "pricing": "8.10 cash plus two contingent value rights, with no verified month-end total value."})
    # One-for-one successor that was not present as a distinct PERMNO in our
    # panel. Reuse the separately verified MOXC pilot closing price.
    pilot = json.loads((data / "tradability/holding_gap_audit.json").read_text(encoding="utf-8-sig"))["pilot_repair"]
    actions.append({"permno": pilot["permno"], "ticker": "MOXC", "first_ineligible_month": "2021-09-01",
                    "positions": [{"ticker": "MOXC", "usd_per_old_share": pilot["successor_august_month_end_price"]}],
                    "source": pilot["corporate_action_source"], "pricing": pilot["price_source"]})
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(actions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Reviewed eligibility dates: {len(actions)}. Supported settlement valuations: {sum(x['positions'] is not None for x in actions)}.")


if __name__ == "__main__":
    main()
