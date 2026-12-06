"""Member B: expanding-window monthly return forecasts with Ridge and Huber-Ridge.

Reads the candidate panel produced by ``data_prep.py`` and fits annual models
using the feature set and evaluation period in the shared configuration. Writes
``predictions.parquet``, ``model_fits_huber.csv``, and a pipeline-compatible copy
named ``model_fits.csv``.

Run independently from the project root::

    python work/code/models.py --panel work/results/candidate_panel.parquet \\
        --config work/code/config.json --mode dev --output work/dev_results
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import spearmanr
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler


OUTPUT_COLUMNS = [
    "permno", "date", "feature_date", "eom", "ticker", "company_name",
    "prc", "me", "beta_60m", "stock_exret", "risk_free", "stock_return",
    "fit_information_cutoff", "historical_mean", "pred_ridge", "pred_huber",
]


def _period_start(value: str | pd.Timestamp) -> pd.Timestamp:
    return pd.Period(value, freq="M").to_timestamp()


def _read_panel(panel_path: Path, features: list[str]) -> pd.DataFrame:
    """Load and check Member A's candidate panel."""
    # Keep column names unique when beta_60m is also a feature.
    required = list(dict.fromkeys([
        "permno", "date", "feature_date", "eom", "ticker", "company_name",
        "prc", "me", "beta_60m", "stock_exret", "risk_free", "stock_return",
        *features,
    ]))
    panel = pd.read_parquet(panel_path, engine="pyarrow")
    missing = [column for column in required if column not in panel.columns]
    if missing:
        raise ValueError("candidate_panel.parquet is missing columns: " + ", ".join(missing))
    panel = panel[required].copy()
    panel["date"] = pd.to_datetime(panel["date"], errors="raise")
    panel["feature_date"] = pd.to_datetime(panel["feature_date"], errors="raise")
    panel["eom"] = pd.to_datetime(panel["eom"], errors="raise")
    if panel[["permno", "date"]].isna().any().any():
        raise ValueError("Candidate panel contains missing (permno, date) keys.")
    if panel.duplicated(["permno", "date"]).any():
        raise ValueError("Duplicate (permno, holding month) rows in candidate panel.")
    if not panel["date"].eq(panel["date"].dt.to_period("M").dt.to_timestamp()).all():
        raise ValueError("date must be the first day of the holding month.")
    if not panel["eom"].eq(panel["eom"] + pd.offsets.MonthEnd(0)).all():
        raise ValueError("eom must contain calendar month ends.")
    if (panel["feature_date"] > panel["eom"]).any():
        raise ValueError("A source observation is later than its feature-month end.")
    if not (panel["eom"].dt.to_period("M") + 1).eq(panel["date"].dt.to_period("M")).all():
        raise ValueError("Holding month must immediately follow feature month.")

    numeric = list(dict.fromkeys(features + [
        "permno", "prc", "me", "beta_60m", "stock_exret", "risk_free", "stock_return"
    ]))
    for column in numeric:
        panel[column] = pd.to_numeric(panel[column], errors="raise")
    panel[features] = panel[features].replace([np.inf, -np.inf], np.nan)
    panel.sort_values(["date", "permno"], inplace=True, kind="mergesort")
    panel.reset_index(drop=True, inplace=True)
    return panel


def fit_preprocessor(frame: pd.DataFrame, features: list[str]):
    """Fit the preprocessing values on the current fitting sample."""
    # Use all rows, including rows without an observed future return.
    values = frame[features].astype(float)
    bounds = values.quantile([0.01, 0.99])
    lower, upper = bounds.loc[0.01], bounds.loc[0.99]
    clipped = values.clip(lower=lower, upper=upper, axis="columns")
    medians = clipped.median().fillna(0.0)
    unavailable = values.notna().sum().eq(0)
    filled = clipped.fillna(medians)
    if unavailable.any():
        filled.loc[:, unavailable] = 0.0
    scaler = StandardScaler().fit(filled.to_numpy(dtype=float))
    return lower, upper, medians, unavailable, scaler


def transform(frame: pd.DataFrame, features: list[str], preprocessor) -> np.ndarray:
    """Apply the saved preprocessing values to another sample."""
    lower, upper, medians, unavailable, scaler = preprocessor
    filled = frame[features].astype(float).replace([np.inf, -np.inf], np.nan)
    filled = filled.clip(lower=lower, upper=upper, axis="columns").fillna(medians)
    if unavailable.any():
        filled.loc[:, unavailable] = 0.0
    result = scaler.transform(filled.to_numpy(dtype=float))
    if not np.isfinite(result).all():
        raise ValueError("Nonfinite transformed characteristics.")
    return result


def _fit_ridge(x: np.ndarray, y: np.ndarray, lam: float) -> Ridge:
    # Scale sklearn's summed loss by n to match the configured lambda.
    model = Ridge(alpha=float(lam) * len(y), fit_intercept=True)
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        model.fit(x, y)
    return model


def _huber_delta(y: np.ndarray, huber_c: float, min_delta: float) -> float:
    """Calculate the Huber threshold from the fitting labels."""
    median = float(np.median(y))
    mad = float(np.median(np.abs(y - median)))
    return max(float(min_delta), float(huber_c) * 1.4826 * mad)


def _fit_huber_ridge(
    x: np.ndarray, y: np.ndarray, lam: float, delta: float, initial: Ridge | None = None
) -> tuple[np.ndarray, float, bool, float, str]:
    """Fit Huber-Ridge with an unpenalized intercept."""
    n, p = x.shape
    if initial is None:
        start = np.r_[np.zeros(p), float(np.median(y))]
    else:
        start = np.r_[np.asarray(initial.coef_, dtype=float), float(initial.intercept_)]

    def objective(theta: np.ndarray) -> tuple[float, np.ndarray]:
        # Calculate the Huber loss and its gradient.
        beta, intercept = theta[:p], theta[p]
        residual = y - (x @ beta + intercept)
        absolute = np.abs(residual)
        quadratic = absolute <= delta
        losses = np.where(quadratic, 0.5 * residual**2,
                          delta * (absolute - 0.5 * delta))
        psi = np.where(quadratic, residual, delta * np.sign(residual))
        value = float(losses.mean() + 0.5 * lam * np.dot(beta, beta))
        grad_beta = -(x.T @ psi) / n + lam * beta
        grad_intercept = -float(psi.mean())
        return value, np.r_[grad_beta, grad_intercept]

    result = minimize(objective, start, method="L-BFGS-B", jac=True,
                      options={"maxiter": 2000, "ftol": 1e-10, "gtol": 1e-7})
    theta = np.asarray(result.x, dtype=float)
    residual = y - (x @ theta[:p] + theta[p])
    outlier_fraction = float(np.mean(np.abs(residual) > delta))
    if not np.isfinite(theta).all() or not np.isfinite(result.fun):
        raise RuntimeError("Huber-Ridge optimizer returned nonfinite parameters.")
    return theta[:p], float(theta[p]), bool(result.success), outlier_fraction, str(result.message)


def _mean_monthly_rank_ic(frame: pd.DataFrame, prediction: np.ndarray) -> float:
    """Calculate and average monthly cross-sectional Rank IC."""
    values = frame[["date", "stock_exret"]].copy()
    values["prediction"] = prediction
    monthly = []
    for _, month in values.groupby("date", sort=True):
        if len(month) < 2 or month["stock_exret"].nunique() < 2 or month["prediction"].nunique() < 2:
            continue
        ic = spearmanr(month["prediction"].to_numpy(), month["stock_exret"].to_numpy()).statistic
        if np.isfinite(ic):
            monthly.append(float(ic))
    return float(np.mean(monthly)) if monthly else float("nan")


def _select_lambda(model_name: str, x_train: np.ndarray, y_train: np.ndarray,
                   x_val: np.ndarray, val: pd.DataFrame,
                   alphas: list[float], huber_c: float, min_delta: float) -> tuple[float, float, float]:
    y_val = val["stock_exret"].to_numpy(dtype=float)
    delta = _huber_delta(y_train, huber_c, min_delta) if model_name == "huber" else np.nan
    rows = []
    for lam in sorted(float(value) for value in alphas):
        if model_name == "ridge":
            fitted = _fit_ridge(x_train, y_train, lam)
            pred = fitted.predict(x_val)
        else:
            ridge_init = _fit_ridge(x_train, y_train, lam)
            coef, intercept, _, _, _ = _fit_huber_ridge(x_train, y_train, lam, delta, ridge_init)
            pred = x_val @ coef + intercept
        ic = _mean_monthly_rank_ic(val, pred)
        mse = float(np.mean((y_val - pred) ** 2))
        rows.append((lam, ic, mse))
    valid = [row for row in rows if np.isfinite(row[1])]
    if not valid:
        raise ValueError("Validation period has no computable monthly Rank IC.")
    best_ic = max(row[1] for row in valid)
    # If IC is tied, choose the larger lambda.
    tied = [row for row in valid if np.isclose(row[1], best_ic, rtol=0.0, atol=1e-12)]
    best = max(tied, key=lambda row: row[0])
    return best[0], best[1], best[2]


def _year_forecast(panel: pd.DataFrame, features: list[str], year: int,
                   start: pd.Timestamp, end: pd.Timestamp, val_years: int,
                   alphas: list[float], huber_c: float, min_delta: float):
    # Split the data by holding month and keep each annual model fixed during the year.
    test_start = pd.Timestamp(year, 1, 1)
    test_stop = pd.Timestamp(year + 1, 1, 1)
    validation_start = pd.Timestamp(year - val_years, 1, 1)
    train = panel.loc[panel["date"] < validation_start]
    validation = panel.loc[(panel["date"] >= validation_start) & (panel["date"] < test_start)]
    history = panel.loc[panel["date"] < test_start]
    end_next = end + pd.offsets.MonthBegin(1)
    test = panel.loc[(panel["date"] >= max(start, test_start)) &
                     (panel["date"] < min(end_next, test_stop))]
    if train.empty or validation.empty or history.empty or test.empty:
        raise ValueError(f"Empty train/validation/history/test sample for {year}.")

    # Use known labels for fitting and validation only; predict every test candidate.
    train_known = np.isfinite(train["stock_exret"].to_numpy(dtype=float, na_value=np.nan))
    val_known = np.isfinite(validation["stock_exret"].to_numpy(dtype=float, na_value=np.nan))
    history_known = np.isfinite(history["stock_exret"].to_numpy(dtype=float, na_value=np.nan))
    if not train_known.any() or not val_known.any() or not history_known.any():
        raise ValueError(f"No labeled train, validation or history rows for {year}.")

    # Prepare train and validation data for lambda selection.
    train_pre = fit_preprocessor(train, features)
    x_train_all = transform(train, features, train_pre)
    x_train, y_train = x_train_all[train_known], train.loc[train_known, "stock_exret"].to_numpy(dtype=float)
    val_labeled = validation.loc[val_known]
    x_val = transform(val_labeled, features, train_pre)

    hyper = {}
    for name in ("ridge", "huber"):
        hyper[name] = _select_lambda(name, x_train, y_train, x_val, val_labeled,
                                     alphas, huber_c, min_delta)

    history_pre = fit_preprocessor(history, features)
    x_history_all = transform(history, features, history_pre)
    y_history_all = history["stock_exret"].to_numpy(dtype=float, na_value=np.nan)
    x_history = x_history_all[history_known]
    y_history = y_history_all[history_known]
    x_test = transform(test, features, history_pre)
    # Keep all test rows, including rows with missing future returns.
    output = test[OUTPUT_COLUMNS[:12]].copy()
    output["fit_information_cutoff"] = test_start - pd.offsets.Day(1)
    output["historical_mean"] = float(np.mean(y_history))

    fit_records = []
    for name in ("ridge", "huber"):
        best_lambda, best_ic, best_mse = hyper[name]
        ridge_init = _fit_ridge(x_history, y_history, best_lambda)
        if name == "ridge":
            fitted = ridge_init
            prediction = fitted.predict(x_test)
            coef = np.asarray(fitted.coef_, dtype=float)
            intercept = float(fitted.intercept_)
            delta, outlier_frac, converged, message = np.nan, np.nan, True, "Ridge closed-form solver"
        else:
            delta = _huber_delta(y_history, huber_c, min_delta)
            coef, intercept, converged, outlier_frac, message = _fit_huber_ridge(
                x_history, y_history, best_lambda, delta, ridge_init)
            prediction = x_test @ coef + intercept
        if not np.isfinite(prediction).all():
            raise ValueError(f"Nonfinite {name} predictions for {year}.")
        output["pred_ridge" if name == "ridge" else "pred_huber"] = prediction
        record = {
            "forecast_year": year, "model_name": name,
            "train_count": int(train_known.sum()), "val_count": int(val_known.sum()),
            "refit_count": int(history_known.sum()), "test_count": int(len(test)),
            "best_lambda": best_lambda, "best_val_mean_ic": best_ic,
            "best_val_mse": best_mse, "huber_delta": delta,
            "outlier_frac": outlier_frac, "converged": converged,
            "optimizer_message": message, "intercept": intercept,
        }
        record.update({f"coef_{feature}": float(value) for feature, value in zip(features, coef)})
        fit_records.append(record)
    return output, fit_records


def run_models(panel_path: Path, config: dict, mode: str, output_dir: Path) -> dict[str, Path]:
    """Run the annual models and save predictions and fit results."""
    if mode not in config["periods"]:
        raise ValueError(f"Unknown mode {mode!r}; expected one of {sorted(config['periods'])}.")
    # Read the active feature set and model settings from config.json.
    features = list(config["feature_sets"][config["active_feature_set"]])
    if not features or len(features) != len(set(features)):
        raise ValueError("Active feature set must be nonempty and contain distinct columns.")
    periods = config["periods"][mode]
    start, end = _period_start(periods["start"]), _period_start(periods["end"])
    val_years = int(periods["val_years"])
    model_config = config["model"]
    alphas = [float(value) for value in model_config["alphas"]]
    if not alphas or any(not np.isfinite(a) or a <= 0 for a in alphas):
        raise ValueError("model.alphas must contain positive finite values.")
    huber_c, min_delta = float(model_config["huber_c"]), float(model_config["min_delta"])
    if val_years < 1 or huber_c <= 0 or min_delta <= 0:
        raise ValueError("val_years, huber_c and min_delta must be positive.")

    panel = _read_panel(Path(panel_path), features)
    outputs, fits = [], []
    for year in range(start.year, end.year + 1):
        print(f"[models] {year}: preparing expanding-window fits ...", flush=True)
        forecast, records = _year_forecast(panel, features, year, start, end, val_years,
                                           alphas, huber_c, min_delta)
        outputs.append(forecast)
        fits.extend(records)
        for record in records:
            print("[models] {forecast_year} {model_name}: lambda={best_lambda:g}, "
                  "validation mean Rank IC={best_val_mean_ic:.6g}, test rows={test_count}".format(**record),
                  flush=True)

    result = pd.concat(outputs, ignore_index=True).sort_values(["date", "permno"], kind="mergesort")
    expected = pd.period_range(start, end, freq="M")
    actual = pd.PeriodIndex(result["date"], freq="M").unique()
    if len(expected.difference(actual)):
        raise ValueError("Forecast output does not cover every requested holding month.")
    if result[["pred_ridge", "pred_huber", "risk_free"]].isna().any().any():
        raise ValueError("Missing prediction or risk-free values in output.")
    if not np.isfinite(result[["pred_ridge", "pred_huber", "risk_free"]].to_numpy(dtype=float)).all():
        raise ValueError("Nonfinite prediction or risk-free values in output.")
    if not pd.to_datetime(result["fit_information_cutoff"]).lt(result["date"]).all():
        raise ValueError("Model information cutoff must precede each holding month.")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    predictions_path = output_dir / "predictions.parquet"
    # Save the named fit file and the filename expected by run.py.
    fits_path = output_dir / "model_fits_huber.csv"
    compatibility_fits_path = output_dir / "model_fits.csv"
    result.to_parquet(predictions_path, index=False, engine="pyarrow")
    fits_frame = pd.DataFrame(fits)
    fits_frame.to_csv(fits_path, index=False, encoding="utf-8-sig")
    # run.py and the code README specify model_fits.csv; keep it as a same-content alias.
    fits_frame.to_csv(compatibility_fits_path, index=False, encoding="utf-8-sig")
    print(f"[models] saved {len(result):,} predictions to {predictions_path}", flush=True)
    print(f"[models] saved annual fit diagnostics to {fits_path}", flush=True)
    return {"predictions": predictions_path, "model_fits": fits_path,
            "model_fits_compat": compatibility_fits_path}


def main() -> None:
    """Run the model module from the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, default=Path("work/results/candidate_panel.parquet"))
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parent / "config.json")
    parser.add_argument("--mode", choices=("dev", "oos"), default="oos")
    parser.add_argument("--output", type=Path, default=Path("work/results"))
    args = parser.parse_args()
    with args.config.open("r", encoding="utf-8") as stream:
        config = json.load(stream)
    run_models(args.panel, config, args.mode, args.output)


if __name__ == "__main__":
    main()
