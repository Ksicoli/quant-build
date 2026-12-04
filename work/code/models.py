"""ECON1501: chronological stock-return prediction with linear models.

Adapted from Chengyu Zhang's existing course/research teaching examples.
This is a starting point to explain and improve, not a finished strategy.

Dependencies: python -m pip install numpy pandas pyarrow scikit-learn
Examples (use python3 on macOS when appropriate):
    python penalized_linear.py --data chars_final_with_names.parquet
    python penalized_linear.py --models ols ridge lasso elasticnet
    python penalized_linear.py --test-end 2021-03 --features be_me ret_12_1

Download the instructor's dataset from the announced cloud link. The default
data location is beside this script; --data accepts another downloaded path.
No text, separate feature-list file, external factor file, or network is used.

For features in month t, ret_exc_lead1m is already the excess return in t+1.
Do not shift it again. All split dates below describe RETURN months. January
2021 predictions use December 2020 features. Each year, train on expanding
history, validate on the preceding two calendar years, then refit on all
history with mature labels before that test year. No within-year refitting.
First split: train February 2015--December 2018; validate 2019--2020; test 2021.
Fix the procedure before looking at test performance. Repeated redesign after
seeing historical test results makes those results part of model development.

Feature clipping at the fitting sample's 1st/99th percentiles is followed by
median imputation and scaling. All three transformations are fitted on
fitting-period features only. Missing future labels do not remove rows from
preprocessing or prediction; only supervised fitting/scoring excludes
unavailable labels. Future RETURNS are never clipped. Source accounting
vintages and the historical investable universe are not certified here.

The generated predictions.csv has date = first day of the holding month;
feature_date/eom preserve source dates. Name/ticker fields are display labels,
not predictors. Returns are decimals, not percentages. The last panel month
is labelled August 2026 but source observations end on or before August 28.
"""

import argparse
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import ElasticNet, Lasso, LinearRegression, Ridge
from sklearn.preprocessing import StandardScaler


# Exact 147-characteristic whitelist for this dataset; no auxiliary outcomes,
# identifiers, names or provenance flags are accepted as extra predictors.
FEATURES = """
age aliq_at aliq_mat ami_126d at_be at_gr1 at_me at_turnover be_gr1a be_me
beta_60m beta_dimson_21d betabab_1260d betadown_252d bev_mev bidaskhl_21d
capex_abn capx_gr1 capx_gr2 capx_gr3 cash_at chcsho_12m coa_gr1a col_gr1a
cop_at cop_atl1 corr_1260d coskew_21d cowc_gr1a dbnetis_at debt_gr3 debt_me
dgp_dsale div12m_me dolvol_126d dolvol_var_126d dsale_dinv dsale_drec dsale_dsga
earnings_variability ebit_bev ebit_sale ebitda_mev emp_gr1 eq_dur eqnetis_at
eqnpo_12m eqnpo_me eqpo_me f_score fcf_me fnl_gr1a gp_at gp_atl1 intrinsic_value
inv_gr1 inv_gr1a iskew_capm_21d iskew_ff3_21d iskew_hxz4_21d ivol_capm_21d
ivol_capm_252d ivol_ff3_21d ivol_hxz4_21d kz_index lnoa_gr1a lti_gr1a
market_equity mispricing_mgmt mispricing_perf ncoa_gr1a ncol_gr1a netdebt_me
netis_at nfna_gr1a ni_ar1 ni_be ni_inc8q ni_ivol ni_me niq_at niq_at_chg1
niq_be niq_be_chg1 niq_su nncoa_gr1a noa_at noa_gr1a o_score oaccruals_at
oaccruals_ni ocf_at ocf_at_chg1 ocf_me ocfq_saleq_std op_at op_atl1 ope_be
ope_bel1 opex_at pi_nix ppeinv_gr1a prc prc_highprc_252d qmj qmj_growth
qmj_prof qmj_safety rd_me rd_sale rd5_at resff3_12_1 resff3_6_1 ret_1_0
ret_12_1 ret_12_7 ret_3_1 ret_6_1 ret_60_12 ret_9_1 rmax1_21d rmax5_21d
rmax5_rvol_21d rskew_21d rvol_21d sale_bev sale_emp_gr1 sale_gr1 sale_gr3
sale_me saleq_gr1 saleq_su seas_1_1an seas_1_1na seas_2_5an seas_2_5na
sti_gr1a taccruals_at taccruals_ni tangibility tax_gr1a turnover_126d
turnover_var_126d z_score zero_trades_126d zero_trades_21d zero_trades_252d
""".split()


def month_start(value):
    return pd.Period(value, freq="M").to_timestamp()


def load_panel(path, features):
    """Align supplied forward targets without requiring a next security row."""
    metadata = ["permno", "date", "eom", "ret", "ret_exc", "ret_exc_lead1m",
                "me", "ticker", "company_name", "ticker_name_reference_date"]
    panel = pd.read_parquet(path, columns=list(dict.fromkeys(metadata + features)), engine="pyarrow")
    panel["feature_date"] = pd.to_datetime(panel.pop("date"))
    panel["eom"] = pd.to_datetime(panel["eom"])
    if panel[["permno", "eom"]].isna().any().any():
        raise ValueError("Missing security/month identifiers.")
    if panel.duplicated(["permno", "eom"]).any():
        raise ValueError("Duplicate (permno, eom) observations.")
    if not panel["eom"].eq(panel["eom"] + pd.offsets.MonthEnd(0)).all():
        raise ValueError("eom must contain calendar month ends.")
    if (panel["feature_date"] > panel["eom"]).any():
        raise ValueError("A source observation is later than its feature-month end.")

    # EX POST accounting input only. This is the panel's implied RF, not an
    # independently sourced Treasury-bill benchmark or a prediction feature.
    implied_rf = panel["ret"].astype(float) - panel["ret_exc"].astype(float)
    if not np.isfinite(implied_rf).all():
        raise ValueError("Cannot recover a finite panel risk-free return.")
    rf = implied_rf.groupby(panel["eom"].dt.to_period("M")).agg(["min", "max", "median"])
    if ((rf["max"] - rf["min"]) > 1e-10).any():
        raise ValueError("ret - ret_exc differs across stocks within a month.")
    target_period = panel["eom"].dt.to_period("M") + 1
    panel["date"] = target_period.dt.to_timestamp()
    panel["risk_free"] = target_period.map(rf["median"])
    panel["stock_exret"] = panel.pop("ret_exc_lead1m").astype(float)
    panel["stock_return"] = panel["stock_exret"] + panel["risk_free"]
    # Forward labels sometimes exist even without a next-month security row.
    # A same-security join would incorrectly discard those supplied outcomes.
    panel.drop(columns=["ret", "ret_exc"], inplace=True)
    # Build one numeric block, avoiding hundreds of fragmented assignments.
    # Explicit float dtype also makes percentile clipping version-independent.
    numeric = panel[features].apply(pd.to_numeric, errors="raise").astype(float)
    numeric.replace([np.inf, -np.inf], np.nan, inplace=True)
    panel = pd.concat([panel.drop(columns=features), numeric], axis=1)
    panel.sort_values(["date", "permno"], inplace=True)
    panel.reset_index(drop=True, inplace=True)
    return panel


def fit_preprocessor(frame, features):
    """Fit on all fitting-period features, irrespective of future labels."""
    bounds = frame[features].quantile([0.01, 0.99])
    lower, upper = bounds.loc[0.01], bounds.loc[0.99]
    clipped = frame[features].clip(lower=lower, upper=upper, axis="columns")
    medians = clipped.median().fillna(0.0)
    unavailable = frame[features].notna().sum().eq(0)
    filled = clipped.fillna(medians)
    filled.loc[:, unavailable] = 0.0
    scaler = StandardScaler().fit(filled.to_numpy(dtype=float))
    return lower, upper, medians, unavailable, scaler


def transform(frame, features, preprocessing):
    lower, upper, medians, unavailable, scaler = preprocessing
    filled = frame[features].clip(lower=lower, upper=upper, axis="columns").fillna(medians)
    # Features entirely missing during fitting stay zero in validation/test.
    filled.loc[:, unavailable] = 0.0
    result = scaler.transform(filled.to_numpy(dtype=float))
    if not np.isfinite(result).all():
        raise ValueError("Nonfinite transformed predictors; inspect scales/outliers.")
    return result


def make_model(name, alpha, n_fit):
    """Ridge alpha denotes lambda in mean squared error + lambda*||beta||^2.

    sklearn Ridge uses SUM squared error, so multiply lambda by n_fit.
    Lasso/elastic-net use their half-mean-squared-error convention; alphas
    are not directly comparable across model types. Intercepts are fitted.
    """
    if name == "ols":
        return LinearRegression()
    if name == "ridge":
        return Ridge(alpha=alpha * n_fit)
    if name == "lasso":
        return Lasso(alpha=alpha, max_iter=20000, tol=1e-4)
    if name == "elasticnet":
        return ElasticNet(alpha=alpha, l1_ratio=0.5, max_iter=20000, tol=1e-4)
    raise ValueError("Unknown model: " + name)


def train_model(model, x, y):
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        model.fit(x, y)
    return model


def run_forecasts(panel, features, models, start, end, alphas=None):
    outputs = []
    for year in range(start.year, end.year + 1):
        test_start, test_stop = pd.Timestamp(year, 1, 1), pd.Timestamp(year + 1, 1, 1)
        validation_start = pd.Timestamp(year - 2, 1, 1)
        train = panel[panel["date"] < validation_start]
        validation = panel[(panel["date"] >= validation_start) & (panel["date"] < test_start)]
        history = panel[panel["date"] < test_start]
        test = panel[(panel["date"] >= max(start, test_start)) &
                     (panel["date"] < min(end + pd.offsets.MonthBegin(1), test_stop))]
        if test.empty or train.empty or validation.empty:
            raise ValueError("Empty training, validation or test sample for {}.".format(year))
        train_known = np.isfinite(train["stock_exret"].to_numpy())
        val_known = np.isfinite(validation["stock_exret"].to_numpy())
        history_known = np.isfinite(history["stock_exret"].to_numpy())
        if not train_known.any() or not val_known.any():
            raise ValueError("No observed training or validation targets.")
        pre = fit_preprocessor(train, features)
        x_train = transform(train, features, pre)[train_known]
        x_val = transform(validation, features, pre)[val_known]
        y_train = train.loc[train_known, "stock_exret"].to_numpy()
        y_val = validation.loc[val_known, "stock_exret"].to_numpy()
        refit_pre = fit_preprocessor(history, features)
        x_history = transform(history, features, refit_pre)[history_known]
        x_test = transform(test, features, refit_pre)
        y_history = history.loc[history_known, "stock_exret"].to_numpy()
        columns = ["permno", "date", "feature_date", "eom", "ticker", "company_name",
                   "ticker_name_reference_date", "me", "stock_exret", "risk_free", "stock_return"]
        out = test[columns].copy()
        out["training_end"] = validation_start - pd.Timedelta(days=1)
        out["validation_start"] = validation_start
        out["fit_information_cutoff"] = test_start - pd.Timedelta(days=1)
        out["historical_mean"] = float(y_history.mean())
        print("{}: train={}, validation={}, refit={} labeled; predict={} ({} labels missing)".format(
            year, len(y_train), len(y_val), len(y_history), len(test), test["stock_exret"].isna().sum()))
        for name in models:
            grid = ([0.0] if name == "ols" else alphas if alphas is not None else
                    np.logspace(-4, 2, 7) if name == "ridge" else np.logspace(-5, -1, 5))
            scores = []
            for alpha in grid:
                fitted = train_model(make_model(name, float(alpha), len(y_train)), x_train, y_train)
                scores.append(float(np.mean((y_val - fitted.predict(x_val)) ** 2)))
            best = float(grid[int(np.argmin(scores))])
            fitted = train_model(make_model(name, best, len(y_history)), x_history, y_history)
            prediction = fitted.predict(x_test)
            if not np.isfinite(prediction).all():
                raise ValueError("Nonfinite {} predictions in {}.".format(name, year))
            out[name], out[name + "_alpha"] = prediction, best
            print("  {}: alpha={:.6g}, validation MSE={:.6g}".format(name, best, min(scores)))
        outputs.append(out)
    result = pd.concat(outputs, ignore_index=True)
    expected = pd.period_range(start, end, freq="M")
    actual = pd.PeriodIndex(result["date"], freq="M").unique()
    if len(expected.difference(actual)):
        raise ValueError("A requested holding month has no predictions.")
    if result["risk_free"].isna().any():
        raise ValueError("No panel accounting risk-free return for a requested holding month.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parent / "chars_final_with_names.parquet")
    parser.add_argument("--output", type=Path, default=Path("predictions.csv"))
    parser.add_argument("--test-start", default="2021-01")
    parser.add_argument("--test-end", default="2026-08")
    parser.add_argument("--models", nargs="+", choices=["ols", "ridge", "lasso", "elasticnet"], default=["ridge"])
    parser.add_argument("--features", nargs="+", default=FEATURES, help="Optional subset of the embedded feature list.")
    parser.add_argument("--alphas", nargs="+", type=float, help="Positive grid for requested penalized models.")
    args = parser.parse_args()
    start, end = month_start(args.test_start), month_start(args.test_end)
    if start < month_start("2021-01") or end > month_start("2026-08") or start > end:
        parser.error("Use increasing holding months within January 2021--August 2026.")
    if len(args.features) != len(set(args.features)) or not set(args.features).issubset(FEATURES):
        parser.error("--features must be distinct names from the embedded whitelist.")
    if args.alphas is not None and any(not np.isfinite(x) or x <= 0 for x in args.alphas):
        parser.error("Regularization parameters must be positive and finite.")
    print("Loading {} selected characteristics from {} ...".format(len(args.features), args.data), flush=True)
    panel = load_panel(args.data, args.features)
    print("Loaded {} stock-month rows; preparing chronological fits.".format(len(panel)), flush=True)
    result = run_forecasts(panel, args.features, args.models, start, end, args.alphas)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False)
    known = np.isfinite(result["stock_exret"].to_numpy())
    y = result.loc[known, "stock_exret"].to_numpy()
    denominator = float(np.sum(y ** 2))
    print("Saved {} rows to {}: {} observed, {} unavailable outcomes retained.".format(
        len(result), args.output, int(known.sum()), int((~known).sum())))
    for model in ["historical_mean"] + args.models:
        errors = y - result.loc[known, model].to_numpy()
        r2 = 1 - float(np.sum(errors ** 2)) / denominator if denominator > 0 else np.nan
        print("{}: MSE={:.6g}, OOS R2 against zero={:.6g}".format(model, np.mean(errors ** 2), r2))


if __name__ == "__main__":
    main()
