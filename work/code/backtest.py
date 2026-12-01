"""Build four equal-weight portfolios from Member B's monthly predictions.

Trading costs follow the course example's full stock purchases plus sales
convention. The separate half-L1 turnover measure includes the cash balance.
Both measures compare new targets with the previous post-return, post-fee
weights. Selection uses only scores, identifiers and prior target holdings.

Usage from the repository root:
    python work/code/backtest.py --predictions work/dev_results/predictions.parquet --output work/dev_results
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd


STRATEGIES = (
    ("A_Ridge_Top150", "pred_ridge", False),
    ("B_Huber_Top150", "pred_huber", False),
    ("C_Ridge_Buffer", "pred_ridge", True),
    ("D_Huber_Buffer", "pred_huber", True),
)
HOLDINGS_COLUMNS = [
    "strategy", "date", "permno", "ticker", "company_name", "rank", "score",
    "weight", "selection_source", "outcome_available", "stock_exret",
    "stock_return", "prc", "me", "beta_60m",
]
NUMERIC_INPUTS = [
    "permno", "pred_ridge", "pred_huber", "risk_free", "stock_exret",
    "stock_return", "prc", "me", "beta_60m",
]
PATH_COLUMNS = (
    "traded", "turnover_half_l1", "cost", "gross_return", "net_return",
    "net_excess_return", "wealth", "drawdown", "long_excess_contribution",
    "short_excess_contribution",
)


def _load_predictions(path: Path) -> pd.DataFrame:
    predictions = pd.read_parquet(path)
    required = {"date", "ticker", "company_name", *NUMERIC_INPUTS}
    missing = required - set(predictions.columns)
    if missing:
        raise ValueError(f"Missing prediction columns: {', '.join(sorted(missing))}")
    if predictions.empty:
        raise ValueError("No holding-month predictions.")

    for column in NUMERIC_INPUTS:
        predictions[column] = pd.to_numeric(predictions[column], errors="raise")
    permno = predictions["permno"]
    if not (np.isfinite(permno) & permno.mod(1).eq(0)).fillna(False).all():
        raise ValueError("PERMNO must be a finite integer identifier.")
    predictions["permno"] = permno.astype("int64")
    dates = pd.to_datetime(predictions["date"])
    months = dates.dt.to_period("M")
    if not dates.eq(months.dt.to_timestamp()).all():
        raise ValueError("Prediction dates must be the first day of the holding month.")
    predictions["date"] = dates
    if predictions.duplicated(["date", "permno"]).any():
        raise ValueError("Duplicate (date, permno) predictions.")
    if months.nunique() != months.max().ordinal - months.min().ordinal + 1:
        raise ValueError("Predictions must cover consecutive holding months.")
    if "eom" in predictions:
        feature_months = pd.to_datetime(predictions["eom"]).dt.to_period("M")
        if not (feature_months + 1).eq(months).all():
            raise ValueError("Holding month must follow the feature month.")
    if "fit_information_cutoff" in predictions:
        cutoff = pd.to_datetime(predictions["fit_information_cutoff"])
        if not cutoff.lt(dates).all():
            raise ValueError("Model information cutoff must precede the holding month.")

    required_values = predictions[["pred_ridge", "pred_huber", "risk_free"]]
    if not np.isfinite(required_values.to_numpy(dtype=float, na_value=np.nan)).all():
        raise ValueError("Predictions and holding-month risk-free rates must be finite.")
    excess = predictions["stock_exret"].to_numpy(dtype=float, na_value=np.nan)
    total = predictions["stock_return"].to_numpy(dtype=float, na_value=np.nan)
    observed = np.isfinite(excess) & np.isfinite(total)
    rf = predictions["risk_free"].to_numpy(dtype=float)
    if not np.allclose(total[observed], excess[observed] + rf[observed], rtol=0, atol=1e-10):
        raise ValueError("Stock total return must equal excess return plus same-month RF.")
    return predictions


def _select_holdings(
    month: pd.DataFrame,
    score_col: str,
    n_stocks: int,
    core: int,
    keep: int,
    buffered: bool,
    previous_targets: set[int] | None,
) -> pd.DataFrame:
    ranked = month.sort_values([score_col, "permno"], ascending=[False, True], kind="mergesort")
    ranked = ranked.assign(rank=np.arange(1, len(ranked) + 1), score=ranked[score_col])
    if not buffered or previous_targets is None:
        source = "initial_top_150" if buffered else "top_150"
        selected = ranked.head(n_stocks).assign(selection_source=source)
    else:
        mandatory = ranked.head(core).assign(selection_source="core_top100")
        buffer = ranked.iloc[core:keep]
        retained = buffer.loc[buffer["permno"].isin(previous_targets)].head(n_stocks - core)
        retained = retained.assign(selection_source="buffer_retained")
        pool = ranked.iloc[core:]
        fill_count = n_stocks - core - len(retained)
        fill = pool.loc[~pool["permno"].isin(retained["permno"])].head(fill_count)
        fill = fill.assign(selection_source="rank_fill")
        selected = pd.concat([mandatory, retained, fill]).sort_values("rank")

    if len(selected) != n_stocks or selected["permno"].duplicated().any():
        raise RuntimeError("Portfolio must contain the configured number of distinct stocks.")
    return selected.assign(weight=1.0 / n_stocks).set_index("permno", drop=False)


def _describe_holdings(selected: pd.DataFrame, rf: float) -> dict:
    weight = selected["weight"]
    missing = ~selected["outcome_available"]
    missing_count = int(missing.sum())
    beta = selected["beta_60m"].to_numpy(dtype=float, na_value=np.nan)
    beta_observed = np.isfinite(beta)
    # Equal weights make the mean of the observed betas the weighted estimate
    # over covered holdings. The coverage column reports the scope of that mean.
    standalone = np.nan
    if missing_count == 0:
        standalone = rf + float((weight * selected["stock_exret"]).sum())
    return {
        "holding_count": len(selected), "long_count": len(selected), "short_count": 0,
        "gross_exposure": 1.0, "net_exposure": 1.0, "cash_weight": 0.0,
        "missing_holdings": missing_count, "missing_gross_weight": float(weight[missing].sum()),
        "standalone_gross_return": standalone,
        "buffer_retained_count": int(selected["selection_source"].eq("buffer_retained").sum()),
        "median_me": selected["me"].median(), "median_prc": selected["prc"].median(),
        "beta_coverage_rate": float(beta_observed.mean()),
        "portfolio_beta": float(beta[beta_observed].mean()) if beta_observed.any() else np.nan,
    }


def _account_path(
    months: list[tuple[dict, pd.DataFrame]],
    cost_bps: float,
    end_allocations: dict[tuple[pd.Timestamp, int], dict[int | str | None, float] | None] | None = None,
    exchange_sales: dict[tuple[pd.Timestamp, int], float] | None = None,
    delayed_sales: dict[pd.Timestamp, dict[str, float]] | None = None,
) -> list[dict]:
    previous_weights = pd.Series(dtype=float)
    previous_cash = cash_wealth = wealth = peak = 1.0
    path_known = True
    records = []

    for summary, selected in months:
        rf = summary["risk_free"]
        cash_wealth *= 1.0 + rf
        row = {**summary, "cost_bps": cost_bps, "cash_wealth": cash_wealth}
        row.update(dict.fromkeys(PATH_COLUMNS, np.nan))
        if delayed_sales:
            row.update(locked_weight_at_open=np.nan, delayed_sale_proceeds=np.nan)
        if summary["missing_holdings"]:
            row["status"] = "missing_selected_outcome"
            path_known = False
        elif not path_known:
            row["status"] = "earlier_gap_prevents_NAV_and_drift_accounting"
        else:
            total = selected["stock_return"]
            if (total < -1.0 - 1e-10).any():
                raise ValueError(f"{summary['date']:%Y-%m}: selected stock return below -100%.")
            sales = (delayed_sales or {}).get(summary["date"], {})
            locked = previous_weights.loc[previous_weights.index.isin(sales)]
            locked_weight = float(locked.sum())
            sale_proceeds = sum(weight * sales[ticker] for ticker, weight in locked.items())
            # A position sold after formation cannot fund the opening rebalance.
            liquid_fraction = 1.0 - locked_weight
            previous_liquid = previous_weights.drop(index=locked.index)
            target = selected["weight"] * liquid_fraction
            identifiers = target.index.union(previous_liquid.index, sort=False) if end_allocations else target.index.union(previous_liquid.index)
            traded = float((target.reindex(identifiers, fill_value=0.0)
                            - previous_liquid.reindex(identifiers, fill_value=0.0)).abs().sum())
            turnover = 0.5 * (traded + abs(previous_cash)) + sale_proceeds
            traded += sale_proceeds
            if exchange_sales:
                # A sale exchanges a stock position for cash in the holding month.
                sale_notional = sum(weight * exchange_sales.get((summary["date"], permno), 0.0)
                                    for permno, weight in target.items())
                traded += sale_notional
                turnover += sale_notional
            cost = cost_bps / 10_000.0 * traded
            gross = liquid_fraction * summary["standalone_gross_return"] + sale_proceeds - locked_weight
            net = gross - cost
            wealth *= 1.0 + net
            peak = max(peak, wealth)
            row.update(traded=traded, turnover_half_l1=turnover, cost=cost,
                       gross_return=gross, net_return=net, net_excess_return=net - rf,
                       wealth=wealth, drawdown=wealth / peak - 1.0,
                       long_excess_contribution=gross - rf, short_excess_contribution=0.0)
            if delayed_sales:
                row.update(locked_weight_at_open=locked_weight, delayed_sale_proceeds=sale_proceeds)
            if net <= -1.0:
                row["status"] = "NAV_exhausted_stop"
                path_known = False
            else:
                row["status"] = "evaluated"
                previous_weights = target * (1.0 + total)
                end_cash = sale_proceeds - cost
                if end_allocations:
                    for permno in target.index:
                        allocation = end_allocations.get((summary["date"], permno))
                        if allocation is None:
                            continue
                        previous_weights.loc[permno] -= target.loc[permno] * (1.0 + total.loc[permno])
                        for successor, factor in allocation.items():
                            value = target.loc[permno] * factor
                            if successor is None:
                                end_cash += value
                            else:
                                previous_weights.loc[successor] = previous_weights.get(successor, 0.0) + value
                previous_weights /= 1.0 + net
                previous_cash = end_cash / (1.0 + net)
                if not np.isclose(previous_weights.sum() + previous_cash, 1.0, rtol=0, atol=1e-10):
                    raise RuntimeError(f"{summary['date']:%Y-%m}: drifted weights do not sum to one.")
        records.append(row)
    return records


def _load_corporate_actions(path: Path | None, predictions: pd.DataFrame) -> tuple[dict, dict, dict, dict]:
    inactive_from, end_allocations, exchange_sales, delayed_sales = {}, {}, {}, {}
    if path is None:
        return inactive_from, end_allocations, exchange_sales, delayed_sales

    starts = predictions.set_index(["date", "permno"])["prc"]
    for event in json.loads(path.read_text(encoding="utf-8-sig")):
        permno = event["permno"]
        first_ineligible = pd.Timestamp(event["first_ineligible_month"])
        if type(permno) is not int or permno <= 0 or permno in inactive_from or first_ineligible.day != 1:
            raise ValueError(f"Invalid or duplicate corporate action for {permno}.")
        inactive_from[permno] = first_ineligible
        key = (first_ineligible - pd.DateOffset(months=1), permno)
        if key not in starts.index:
            continue
        positions = event["positions"]
        if positions is None or not np.isfinite(starts.loc[key]) or starts.loc[key] <= 0:
            end_allocations[key] = None
            continue
        allocation = {}
        for leg in positions:
            successor = leg["ticker"] if "ticker" in leg else leg["permno"]
            value = float(leg["usd_per_old_share"])
            valid_identifier = (successor is None or type(successor) is int and successor > 0 and successor != permno
                                or isinstance(successor, str) and bool(successor.strip()))
            if not valid_identifier or successor in allocation or not np.isfinite(value) or value < 0:
                raise ValueError(f"Invalid or duplicate settlement leg for {permno}.")
            allocation[successor] = value / starts.loc[key]
        end_allocations[key] = allocation
        if event.get("exchange_sale"):
            if allocation.keys() != {None} or allocation[None] <= 0:
                raise ValueError(f"Exchange sale for {permno} must have positive cash proceeds.")
            exchange_sales[key] = allocation[None]
        if "delayed_sale" in event:
            sale = event["delayed_sale"]
            ticker = sale["ticker"]
            trade_date = pd.Timestamp(sale["trade_date"])
            price = float(sale["price_usd_per_old_share"])
            month_sales = delayed_sales.setdefault(first_ineligible, {})
            if (not isinstance(ticker, str) or ticker in month_sales or allocation.keys() != {ticker}
                    or allocation[ticker] <= 0 or not np.isfinite(price) or price <= 0
                    or trade_date.to_period("M").to_timestamp() != first_ineligible or event.get("exchange_sale")):
                raise ValueError(f"Invalid delayed sale for {permno}.")
            month_sales[ticker] = price / (starts.loc[key] * allocation[ticker])
    for (date, permno), allocation in end_allocations.items():
        if allocation and any(p in inactive_from and inactive_from[p] <= date + pd.DateOffset(months=1)
                              for p in allocation):
            raise ValueError(f"Settlement for {permno} uses a successor already inactive by the next formation.")
    return inactive_from, end_allocations, exchange_sales, delayed_sales


def run_backtest(
    predictions_path: Path,
    config: dict,
    output_dir: Path,
    corporate_actions_path: Path | None = None,
) -> None:
    """Write holdings.parquet and monthly.csv for the four portfolio strategies."""
    portfolio = config["portfolio"]
    n_stocks, core, keep = (portfolio[key] for key in ("n_stocks", "buffer_core", "buffer_keep"))
    if not all(type(value) is int for value in (n_stocks, core, keep)) or not 1 <= core <= n_stocks <= keep:
        raise ValueError("Require integer portfolio sizes with 1 <= buffer_core <= n_stocks <= buffer_keep.")
    costs = [float(cost) for cost in portfolio["cost_bps_list"]]
    primary_cost = float(portfolio["primary_cost_bps"])
    if (not costs or len(set(costs)) != len(costs) or not np.isfinite(costs).all()
            or min(costs) < 0 or primary_cost not in costs):
        raise ValueError("Require distinct finite nonnegative fee rates including the primary fee rate.")

    predictions = _load_predictions(predictions_path)
    inactive_from, end_allocations, exchange_sales, delayed_sales = _load_corporate_actions(corporate_actions_path, predictions)
    months = []
    for date, month in predictions.groupby("date", sort=True):
        if inactive_from:
            retired = {permno for permno, first in inactive_from.items() if first <= date}
            month = month.loc[~month["permno"].isin(retired)]
        if len(month) < n_stocks:
            raise ValueError(f"{date:%Y-%m}: only {len(month)} candidates for {n_stocks} holdings.")
        rf_values = month["risk_free"].to_numpy(dtype=float)
        if np.ptp(rf_values) > 1e-10:
            raise ValueError(f"{date:%Y-%m}: inconsistent holding-month risk-free rates.")
        months.append((date, month, float(np.median(rf_values))))

    holdings, records = [], []
    for strategy, score_col, buffered in STRATEGIES:
        previous_targets = None
        strategy_months = []
        for date, month, rf in months:
            selected = _select_holdings(month, score_col, n_stocks, core, keep, buffered, previous_targets)
            previous_targets = set(selected.index)
            for permno in selected.index:
                key = (date, permno)
                if key not in end_allocations:
                    continue
                previous_targets.remove(permno)
                allocation = end_allocations[key]
                result = np.nan if allocation is None else sum(allocation.values()) - 1.0
                selected.loc[permno, ["stock_return", "stock_exret"]] = (result, result - rf)
                if allocation is not None:
                    previous_targets.update(p for p, factor in allocation.items() if p is not None and factor > 0)
            outcomes = selected[["stock_exret", "stock_return"]].to_numpy(dtype=float, na_value=np.nan)
            selected["outcome_available"] = np.isfinite(outcomes).all(axis=1)
            selected["strategy"] = strategy
            summary = {"strategy": strategy, "date": date, "risk_free": rf, "candidate_count": len(month)}
            summary.update(_describe_holdings(selected, rf))
            strategy_months.append((summary, selected))
            holdings.append(selected[HOLDINGS_COLUMNS])
        for cost in costs:
            records.extend(_account_path(strategy_months, cost, end_allocations, exchange_sales, delayed_sales))

    monthly = pd.DataFrame(records)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".backtest-", dir=output_dir) as temp_dir:
        temp_dir = Path(temp_dir)
        pd.concat(holdings, ignore_index=True).to_parquet(temp_dir / "holdings.parquet", index=False)
        monthly.to_csv(temp_dir / "monthly.csv", index=False, encoding="utf-8-sig", date_format="%Y-%m-%d")
        (temp_dir / "monthly.csv").replace(output_dir / "monthly.csv")
        (temp_dir / "holdings.parquet").replace(output_dir / "holdings.parquet")

    print(f"Backtest summary at {primary_cost:g} bps")
    for strategy, path in monthly.loc[monthly["cost_bps"].eq(primary_cost)].groupby("strategy", sort=False):
        valid = path.loc[path["status"].eq("evaluated")]
        blocked = path.loc[~path["status"].eq("evaluated")]
        if valid.empty:
            result = "0 evaluable months"
        else:
            first, last = valid.iloc[0], valid.iloc[-1]
            result = (f"{first['date']:%Y-%m} to {last['date']:%Y-%m}, {len(valid)} months, "
                      f"wealth={last['wealth']:.6f}, max drawdown={valid['drawdown'].min():.2%}")
        if not blocked.empty:
            first_block = blocked.iloc[0]
            result += f"; first blocked month {first_block['date']:%Y-%m} ({first_block['status']})"
        print(f"  {strategy}: {result}")


def main() -> None:
    from run import CODE_DIR, load_config

    parser = argparse.ArgumentParser(description="Build and evaluate the four monthly portfolio strategies.")
    parser.add_argument("--predictions", type=Path, default=Path("work/results/predictions.parquet"))
    parser.add_argument("--config", type=Path, default=CODE_DIR / "config.json")
    parser.add_argument("--output", type=Path, default=Path("work/results"))
    parser.add_argument("--corporate-actions", type=Path, help="Optional dated eligibility and settlement records")
    args = parser.parse_args()
    run_backtest(args.predictions, load_config(args.config), args.output, args.corporate_actions)


if __name__ == "__main__":
    main()
