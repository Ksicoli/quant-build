"""ECON1501 Member D. Evaluate the frozen forecasts and C's monthly portfolios.

From the repository root, after A, B and C:
    python work/code/evaluate.py --output work/results --mode oos
Rates are decimals. Each monthly row is a holding month. No return is imputed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, PercentFormatter
import numpy as np
import pandas as pd


STRATEGIES = ("A_Ridge_Top150", "B_Huber_Top150", "C_Ridge_Buffer", "D_Huber_Buffer")
MODELS = ("historical_mean", "pred_ridge", "pred_huber")
NAMES = ("A  Ridge / Top 150", "B  Huber / Top 150", "C  Ridge / buffer", "D  Huber / buffer")
COLORS = ("#365D92", "#AC541C", "#7562A4", "#067D77")
PAIRS = ((1, 0), (2, 0), (3, 1), (3, 0))


def month_label(value):
    return pd.Timestamp(value).strftime("%Y-%m") if pd.notna(value) else None


def monthly_grid(frame, calendar, keys, name):
    """Validate monthly keys before any pivot, prefix, or cross-sectional join."""
    frame = frame.copy()
    dates = pd.to_datetime(frame["date"], errors="raise")
    if dates.isna().any() or not dates.eq(dates.dt.to_period("M").dt.to_timestamp()).all():
        raise ValueError(f"{name}: expected first-of-month holding dates.")
    frame["date"] = dates
    frame = frame.loc[dates.between(calendar[0], calendar[-1])]
    if frame[keys].isna().any().any() or frame.duplicated(keys).any():
        raise ValueError(f"{name}: missing or duplicate key in {keys}.")
    if not pd.DatetimeIndex(frame.date.unique()).sort_values().equals(calendar):
        raise ValueError(f"{name}: incomplete holding-month calendar.")
    return frame


def validate_inputs(pred, audit, fits, holdings, monthly, dates, fees, primary):
    obs = pred.groupby("date")["stock_exret"].agg(["size", "count"]).reindex(dates)
    if not np.array_equal(obs["size"], audit["candidate_rows"]):
        raise ValueError("A's candidate counts disagree with B's monthly prediction counts.")
    if not np.isfinite(pred[list(MODELS) + ["risk_free"]].to_numpy(dtype=float)).all():
        raise ValueError("Every candidate needs three finite predictions and a risk-free rate.")
    if not np.isfinite(pred["stock_exret"].dropna()).all():
        raise ValueError("Infinite prediction target.")
    rf = pred.groupby("date").risk_free.agg(["min", "max"]).reindex(dates)
    if not (np.allclose(rf["min"], audit.risk_free, atol=1e-10, rtol=0)
            and np.allclose(rf["max"], audit.risk_free, atol=1e-10, rtol=0)):
        raise ValueError("Risk-free series differ between audit and predictions.")
    test_sizes = pred.groupby(pred.date.dt.year).size()
    fit = fits.loc[fits.forecast_year.isin(test_sizes.index)]
    fit_n = fit.pivot(index="forecast_year", columns="model_name", values="test_count")
    for model in ("ridge", "huber"):
        if not np.array_equal(fit_n[model].reindex(test_sizes.index), test_sizes):
            raise ValueError(f"{model}: model_fits.test_count does not match predictions.")
    expected = pd.MultiIndex.from_product([STRATEGIES, fees, dates], names=["strategy", "cost_bps", "date"])
    actual = pd.MultiIndex.from_frame(monthly[expected.names])
    if len(actual) != len(expected) or not expected.difference(actual).empty:
        raise ValueError("Missing or unexpected strategy, cost or holding month in monthly.csv.")
    if not np.allclose(monthly.risk_free, monthly.date.map(audit.risk_free), atol=1e-10, rtol=0):
        raise ValueError("Monthly backtest risk-free returns do not match the audit.")
    main = monthly.loc[monthly.cost_bps.eq(primary)].set_index(["strategy", "date"]).sort_index()
    held = holdings.groupby(["strategy", "date"]).agg(
        n=("permno", "size"), observed=("stock_exret", "count"))
    if (not held.index.equals(main.index)
            or not np.array_equal(held.n, main.holding_count)
            or not np.array_equal(held.n - held.observed, main.missing_holdings)):
        raise ValueError("Holdings and monthly coverage belong to different runs.")
    if not np.isfinite(holdings.weight).all() or holdings.weight.eq(0).any():
        raise ValueError("Holdings must have finite nonzero weights.")
    evaluated = monthly.loc[monthly.status.eq("evaluated")]
    accounting = evaluated[["gross_return", "cost", "net_return", "net_excess_return", "traded", "risk_free"]]
    if (not np.isfinite(accounting).all().all()
            or not np.allclose(evaluated.net_return, evaluated.gross_return - evaluated.cost)
            or not np.allclose(evaluated.net_excess_return, evaluated.net_return - evaluated.risk_free)
            or not np.allclose(evaluated.cost, evaluated.traded * evaluated.cost_bps / 10000)):
        raise ValueError("Inconsistent return or fee accounting on evaluated months.")
    return obs


def forecast_metrics(pred, dates):
    known = pred.dropna(subset=["stock_exret"])
    by_date = known.groupby("date", sort=True)
    ic = pd.DataFrame(index=dates)
    # Pearson correlation of average ranks is Spearman correlation, including ties.
    for model in MODELS[1:]:
        ranks = by_date[["stock_exret", model]].rank(method="average")
        ic[model] = pd.Series({
            date: (g.iloc[:, 0].corr(g.iloc[:, 1]) if g.nunique().min() > 1 else np.nan)
            for date, g in ranks.groupby(known.date)
        })
    y = known.stock_exret.to_numpy(dtype=float)
    denom = np.dot(y, y)
    rows = []
    for model in MODELS:
        err = y - known[model].to_numpy(dtype=float)
        sse = np.dot(err, err)
        row = dict(section="forecast", scope="all_observed_labels", series=model,
                   start=month_label(dates[0]), end=month_label(dates[-1]), months=len(dates),
                   n_candidates=len(pred), n_observed=len(known), missing_labels=len(pred)-len(known),
                   mse=sse / len(y) if len(y) else np.nan,
                   r2_oos_zero=1 - sse / denom if denom > 0 else np.nan)
        if model in ic:
            vals = ic[model].dropna()
            sd = vals.std(ddof=1)
            row.update(ic_months=len(vals), mean_ic=vals.mean(), median_ic=vals.median(),
                       sd_ic=sd, annual_icir=np.sqrt(12)*vals.mean()/sd if sd > 0 else np.nan,
                       positive_ic_share=vals.gt(0).mean())
        rows.append(row)
    return rows, ic


def prefix_length(mask):
    bad = np.flatnonzero(~np.asarray(mask, dtype=bool))
    return int(bad[0]) if len(bad) else len(mask)


def return_metrics(total, excess):
    """The initial $1 is valued at the end of the pre-evaluation month."""
    if not len(total):
        return {}
    if not np.isfinite(total).all() or not np.isfinite(excess).all():
        raise ValueError("A continuous performance series contains a missing return.")
    dates = total.index
    r = total.to_numpy(dtype=float)
    wealth = np.r_[1.0, np.cumprod(1.0 + r)]
    if (wealth <= 0).any():
        raise ValueError("An evaluated path has exhausted its NAV.")
    draw = wealth / np.maximum.accumulate(wealth) - 1
    trough = int(np.argmin(draw))
    peak = int(np.argmax(wealth[:trough + 1]))
    labels = [month_label(dates[0] - pd.DateOffset(months=1)), *map(month_label, dates)]
    sd_ex = excess.std(ddof=1)
    return dict(mean_monthly_return=total.mean(), annual_arithmetic_return=12*total.mean(),
                annual_volatility=np.sqrt(12)*total.std(ddof=1),
                mean_monthly_excess=excess.mean(),
                annual_sharpe=np.sqrt(12)*excess.mean()/sd_ex if sd_ex > 0 else np.nan,
                cumulative_total_return=wealth[-1]-1, cagr=wealth[-1]**(12/len(r))-1,
                max_drawdown=draw[trough], peak_month=labels[peak] if draw[trough] < 0 else None,
                peak_is_initial=(peak == 0) if draw[trough] < 0 else None,
                trough_month=labels[trough] if draw[trough] < 0 else None,
                worst_return=r.min(), worst_month=month_label(dates[int(np.argmin(r))]))


def portfolio_metrics(monthly, dates, fees, primary, rf):
    status = monthly.pivot(index="date", columns=["strategy", "cost_bps"], values="status").reindex(dates)
    ok = status.eq("evaluated")
    common = prefix_length(ok.all(axis=1))
    lengths = {s: prefix_length(ok[s].all(axis=1)) for s in STRATEGIES}
    main = monthly.loc[monthly.cost_bps.eq(primary)]
    static = main.pivot(index="date", columns="strategy", values="standalone_gross_return").reindex(dates)
    static = static.dropna(how="any")
    paths = {(s, f): g.set_index("date").reindex(dates)
             for (s, f), g in monthly.groupby(["strategy", "cost_bps"])}
    rows = []
    for scope in ("common_prefix", "own_prefix"):
        for s in STRATEGIES:
            n = common if scope == "common_prefix" else lengths[s]
            for fee in fees:
                path = paths[s, fee]
                p = path.iloc[:n]
                row = dict(section="portfolio", scope=scope, series=s, cost_bps=fee,
                           start=month_label(dates[0]) if n else None,
                           end=month_label(dates[n-1]) if n else None, months=n,
                           own_prefix_months=lengths[s], total_calendar_months=len(dates),
                           first_own_gap=month_label(dates[lengths[s]]) if lengths[s] < len(dates) else None,
                           common_static_months=len(static),
                           mean_standalone_gross_common=static[s].mean(),
                           mean_gross_return=p.gross_return.mean(), mean_traded_notional=p.traded.mean(),
                           mean_cost=p.cost.mean(), mean_buffer_retained=p.buffer_retained_count.mean(),
                           mean_beta=p.portfolio_beta.mean(), mean_beta_coverage=p.beta_coverage_rate.mean(),
                           mean_holding_count=p.holding_count.mean(), mean_long_count=p.long_count.mean(),
                           mean_short_count=p.short_count.mean(), mean_gross_exposure=p.gross_exposure.mean(),
                           mean_net_exposure=p.net_exposure.mean())
                row.update(return_metrics(p.net_return, p.net_excess_return))
                rows.append(row)
    cash = rf.iloc[:common]
    row = dict(section="portfolio", scope="common_prefix", series="Cash_Benchmark",
               start=month_label(dates[0]) if common else None,
               end=month_label(dates[common-1]) if common else None, months=common,
               mean_gross_return=cash.mean(), mean_cost=0., mean_traded_notional=0.)
    row.update(return_metrics(cash, cash - cash))
    rows.append(row)
    return rows, paths, common, lengths, static


def paired_block_summary(frame, cfg, minimum):
    """Sample overlapping non-circular blocks. Blocks never cross an omitted month."""
    block, reps, seed = (int(cfg[k]) for k in ("bootstrap_block_size", "bootstrap_reps", "random_seed"))
    if block < 1 or reps < 1:
        raise ValueError("Bootstrap block length and repetitions must be positive.")
    values = frame.to_numpy(dtype=float)
    valid = np.isfinite(values).all(axis=1)
    n = int(valid.sum())
    starts = np.array([i for i in range(len(frame)-block+1) if valid[i:i+block].all()
                       and frame.index[i+block-1].to_period("M").ordinal -
                       frame.index[i].to_period("M").ordinal == block-1], dtype=int)
    ci = np.full((2, len(frame.columns)), np.nan)
    status = "insufficient_months" if n < max(block, minimum) else "no_contiguous_block"
    if n >= max(block, minimum) and len(starts):
        rng = np.random.default_rng(seed)
        idx = rng.choice(starts, size=(reps, (n + block - 1)//block))[:, :, None] + np.arange(block)
        means = values[idx.reshape(reps, -1)[:, :n]].mean(axis=1)
        ci = np.quantile(means, [.025, .975], axis=0)
        status = "estimated"
    return [dict(metric=col, estimate=values[valid, j].mean() if n else np.nan,
                 ci_low=ci[0,j], ci_high=ci[1,j], months=n, block_size=block,
                 reps=reps, seed=seed, status=status) for j, col in enumerate(frame.columns)]


def attribution(holdings, ic, paths, dates, common, own, static, cfg, primary):
    rows = []
    def add_ci(scope, comparison, frame, minimum):
        for item in paired_block_summary(frame, cfg, minimum):
            rows.append(dict(section="paired_bootstrap", scope=scope, comparison=comparison,
                             start=month_label(frame.index.min()), end=month_label(frame.index.max()), **item))

    add_ci("all_forecast_months", "B-A", (ic.pred_huber-ic.pred_ridge).to_frame("rank_ic_diff"), 0)
    for left, right in PAIRS:
        a, b = (paths[STRATEGIES[k], primary].iloc[:common] for k in (left, right))
        frame = pd.DataFrame(dict(net_return_diff=a.net_return-b.net_return,
                                  gross_return_diff=a.gross_return-b.gross_return,
                                  cost_saving=b.cost-a.cost))
        add_ci("common_prefix", f"{STRATEGIES[left][0]}-{STRATEGIES[right][0]}", frame, 12)

    strategy = STRATEGIES[3]
    d = paths[strategy, primary]
    d_hold = holdings.loc[holdings.strategy.eq(strategy)].copy()
    # Actual continuous net account vs nominal target-stock arithmetic attribution.
    # A delayed settlement, if present, is separated from tradable target stocks.
    for scope, panel, month_return in (
            ("D_own_prefix", d.iloc[:own[strategy]], "net_excess_return"),
            ("all_common_static_months", d.loc[static.index], "standalone_gross_return")):
        elapsed = panel.index
        series = panel[month_return].copy()
        if scope == "all_common_static_months":
            series -= panel.risk_free
        base = dict(scope=scope, series=strategy, months=len(panel), start=month_label(elapsed.min()),
                    end=month_label(elapsed.max()))
        if panel.empty:
            rows.append(dict(section="concentration_coverage", status="no_evaluable_months", **base))
            continue
        for rank, (date, val) in enumerate(series.nlargest(3).items(), 1):
            positive = series.clip(lower=0).sum()
            rows.append(dict(section="top_month", rank=rank, date=month_label(date), estimate=val,
                             metric=month_return if scope == "D_own_prefix" else "standalone_gross_excess",
                             share_of_positive=val/positive if positive and val > 0 else np.nan, **base))
        stock = d_hold[d_hold.date.isin(elapsed)].sort_values("date").copy()
        if stock.stock_exret.isna().any():
            raise ValueError("A stock is missing its outcome in an evaluable attribution month.")
        allocated = pd.Series(1., index=elapsed)
        if scope == "D_own_prefix" and "locked_weight_at_open" in panel:
            allocated -= panel.locked_weight_at_open
        stock["contribution"] = stock.weight * stock.stock_exret * stock.date.map(allocated)
        totals = stock.groupby("permno").contribution.sum().sort_values(ascending=False, kind="stable")
        names = stock.groupby("permno")[["ticker", "company_name"]].last()
        positive = totals.clip(lower=0).sum()
        for rank, (permno, val) in enumerate(totals.head(5).items(), 1):
            rows.append(dict(section="top_security", rank=rank, permno=int(permno),
                             ticker=names.at[permno,"ticker"], company_name=names.at[permno,"company_name"],
                             metric="sum_weighted_stock_excess", estimate=val,
                             share_of_positive=val/positive if positive and val > 0 else np.nan, **base))
        fee = panel.cost.sum() if scope == "D_own_prefix" else 0.
        residual = series.sum() - totals.sum() + fee
        if ("locked_weight_at_open" not in panel or scope != "D_own_prefix") and abs(residual) > 1e-8:
            raise ValueError("Stock contributions do not reconcile to the portfolio.")
        for key, val in (("sum_stock_excess", totals.sum()), ("settlement_and_funding_residual", residual),
                         ("sum_trading_cost", fee), ("sum_monthly_excess", series.sum())):
            rows.append(dict(section="attribution_reconciliation", metric=key, estimate=val, **base))

    for period, segment in (("pre_2026", dates[dates.year < 2026]), ("2026", dates[dates.year == 2026])):
        if not len(segment):
            continue
        for model in ic:
            vals = ic.loc[segment, model].dropna()
            rows.append(dict(section="source_segment",scope=period,series=model,metric="mean_rank_ic",
                             estimate=vals.mean(),months=len(vals),calendar_months=len(segment),
                             start=month_label(segment[0]),end=month_label(segment[-1])))
        for s in STRATEGIES:
            vals = static[s].reindex(segment).dropna()
            rows.append(dict(section="source_segment",scope=period,series=s,
                             metric="mean_standalone_gross_common",estimate=vals.mean(),months=len(vals),
                             calendar_months=len(segment),start=month_label(segment[0]),end=month_label(segment[-1])))
    return rows


def make_figures(out, ic, audit, counts, paths, dates, common, primary, fees, score):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.labelcolor": "#273846", "text.color": "#233649",
                         "axes.titleweight": "bold", "axes.titlelocation": "left"})
    def save(fig, name):
        fig.savefig(out / name, dpi=300, facecolor="white")
        plt.close(fig)

    def format_time(ax):
        loc = mdates.AutoDateLocator(minticks=3, maxticks=8)
        ax.xaxis.set_major_locator(loc)
        ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))

    def legend(ax, n=2):
        ax.legend(frameon=False, ncol=n, loc="best", fontsize=9)

    def empty_note(ax, message):
        ax.text(.5, .5, message, ha="center", va="center", transform=ax.transAxes,
                color="#4E5F69", bbox=dict(facecolor="white", edgecolor="none", alpha=.90))

    span = f"{month_label(dates[0])} to {month_label(dates[common-1])} ({common} months)" if common else "0 common months"
    if common == 1:
        span = f"{month_label(dates[0])} (1 month)"
    fig, (top, bot) = plt.subplots(2, 1, sharex=True, figsize=(9, 5.6), layout="constrained")
    for model, label, col in zip(MODELS[1:], ("Ridge", "Huber-Ridge"), (COLORS[0], COLORS[3])):
        top.plot(dates, ic[model].cumsum(), label=label, color=col, lw=2)
    top.set(title="Cumulative monthly rank IC", ylabel="Sum of correlations")
    top.axhline(0, color="#9CA9B3", lw=.7)
    legend(top)
    delta = ic.pred_huber - ic.pred_ridge
    bot.bar(dates, delta, width=20, color=np.where(delta.ge(0), COLORS[0], "#C66A43"))
    if delta.notna().any():
        bot.axhline(delta.mean(), color="#273846", ls="--", lw=1.3, label=f"Mean {delta.mean():+.3f}")
        legend(bot, 1)
    bot.axhline(0, color="#8D989F", lw=.7)
    bot.set(title="Monthly rank IC difference", ylabel="Huber minus Ridge", xlabel="Holding month")
    format_time(bot)
    save(fig, "forecast_ic.png")

    fig, (top, bot) = plt.subplots(2, 1, sharex=True, figsize=(9, 5.8), layout="constrained",
                                   gridspec_kw={"height_ratios": [1.75, 1]})
    top.set(title=f"Net wealth at {primary:g} bps: {span}", ylabel="Wealth per initial dollar")
    bot.set(title="Drawdown from the running peak", ylabel="Drawdown", xlabel="Holding month")
    bot.yaxis.set_major_formatter(PercentFormatter(1))
    if common:
        x = pd.DatetimeIndex([dates[0] - pd.DateOffset(months=1), *dates[:common]])
        for label, r, color, style in [
                *((n, paths[s, primary].net_return.iloc[:common], c, ls)
                  for s, n, c, ls in zip(STRATEGIES, NAMES, COLORS, ("-", "-", "--", "--"))),
                ("Cash", audit.risk_free.iloc[:common], "#343F47", ":")]:
            w = np.r_[1., (1+r).cumprod().to_numpy()]
            top.plot(x, w, label=label, color=color, ls=style, lw=1.8, marker="o" if common < 3 else None)
            bot.plot(x, w / np.maximum.accumulate(w) - 1., color=color, ls=style, lw=1.5)
        legend(top, 3)
        if common < 4:
            bot.set_xticks(x)
            bot.set_xticklabels(["Opening", *[d.strftime("%Y-%m") for d in dates[:common]]])
        else:
            format_time(bot)
    else:
        for ax in (top, bot):
            empty_note(ax, "The first holding month is not jointly evaluable.")
    save(fig, "performance.png")

    fig, axs = plt.subplots(1, 3, figsize=(11.2, 4), layout="constrained",
                            gridspec_kw={"width_ratios": [1.25, 1.1, 1]})
    fig.suptitle(f"Transaction costs over the common prefix: {span}", fontsize=14, weight="bold")
    common_score = score.loc[score.scope.eq("common_prefix")]
    for s, c in zip(STRATEGIES, COLORS):
        sub = common_score.loc[common_score.series.eq(s)].set_index("cost_bps").reindex(fees)
        for ax, metric in zip(axs[:2], ("cagr", "annual_sharpe")):
            if metric in sub and sub[metric].notna().any():
                ax.plot(fees, sub[metric], marker="o", ms=4, linewidth=1.5, color=c, label=s[0],
                        ls="--" if s[0] in ("C","D") else "-")
        if common:
            axs[2].bar(s[0], paths[s, primary].traded.iloc[:common].mean(), color=c, width=.63)
    for ax in axs[:2]:
        ax.set_xticks(fees)
        ax.set_xlabel("Fee per dollar traded (bps)")
    axs[0].set_title("Net CAGR")
    axs[0].yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    axs[1].set_title("Annualized Sharpe")
    axs[2].set(title="Mean two-sided trading", xlabel=f"Strategy at {primary:g} bps")
    axs[2].yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    if common:
        legend(axs[0], 2)
    if common < 2:
        empty_note(axs[1], "Needs at least\n2 monthly returns")
    if not common:
        for ax in (axs[0], axs[2]):
            empty_note(ax, "No common prefix")
    elif common == 1:
        fig.supxlabel("CAGR extrapolates one observation. Annualized risk cannot be estimated.", fontsize=9)
    save(fig, "cost_sensitivity.png")

    fig, (top, bot) = plt.subplots(2, 1, sharex=True, figsize=(9, 5.9), layout="constrained",
                                   gridspec_kw={"height_ratios": [1.3, 1]})
    top.plot(dates, audit.candidate_rows, label="Candidates", color=COLORS[0], lw=2)
    top.plot(dates, counts["count"], label="Observed labels", color=COLORS[3], lw=1.6, ls="--")
    top.set(title="Forecast sample and realized-label coverage", ylabel="Stocks")
    rate = top.twinx()
    rate.spines["right"].set_visible(True)
    rate.plot(dates, counts["count"]/counts["size"], color="#965620", alpha=.75, lw=1.1,
              label="Label coverage (right)")
    rate.yaxis.set_major_formatter(PercentFormatter(1, decimals=1))
    rate.set_ylabel("Labels / candidates", color="#965620")
    top.legend([*top.lines, rate.lines[0]], ["Candidates","Observed labels","Label coverage (right)"],
               frameon=False, fontsize=8, ncol=3, loc="lower left")
    for k, (s, color) in enumerate(zip(STRATEGIES, COLORS)):
        values = paths[s, primary].missing_holdings
        bot.scatter(dates + pd.to_timedelta((k-1.5)*3.5, unit="D"), values, s=13, alpha=.8,
                    label=s[0], color=color, marker=("o","s","^","x")[k])
    bot.set(title="Selected holdings with a missing outcome", ylabel="Stocks per strategy", xlabel="Holding month")
    bot.yaxis.set_major_locator(MaxNLocator(integer=True))
    bot.set_ylim(bottom=-.35, top=max(1., bot.get_ylim()[1])+.1)
    legend(bot, 4)
    switch = pd.Timestamp("2026-01-01")
    if dates[0] <= switch <= dates[-1]:
        for ax in (top, bot):
            ax.axvline(switch, ls=":", color="#555E64", lw=1.1)
        fig.supxlabel("Dotted line: Jan 2026 source switch.  Aug 2026 source observations end Aug 28."
                      if pd.Timestamp("2026-08-01") in dates else "Dotted line: Jan 2026 source switch.",
                      fontsize=9)
    format_time(bot)
    save(fig, "coverage.png")


def evaluate_published_scenarios(source, out, cfg):
    """Re-evaluate C's three published, portfolio-level files without joining them to B."""
    names = ("exchange-only", "cash-sensitivity", "estimated-68-month")
    period = cfg["periods"]["oos"]
    dates = pd.date_range(period["start"], period["end"], freq="MS")
    fees = sorted(float(f) for f in cfg["portfolio"]["cost_bps_list"])
    fee = float(cfg["portfolio"]["primary_cost_bps"])
    scores, details = [], []
    for name in names:
        m = monthly_grid(pd.read_csv(Path(source)/name/"monthly.csv"), dates,
                         ["date","strategy","cost_bps"], name)
        rf = m.groupby("date").risk_free.first().reindex(dates)
        if not np.allclose(m.risk_free, m.date.map(rf), rtol=0, atol=1e-10):
            raise ValueError(f"{name}: inconsistent cash benchmark.")
        expected = pd.MultiIndex.from_product([STRATEGIES, fees, dates], names=["strategy","cost_bps","date"])
        if len(m) != len(expected) or len(expected.difference(pd.MultiIndex.from_frame(m[expected.names]))):
            raise ValueError(f"{name}: invalid monthly panel.")
        observed = m.loc[m.status.eq("evaluated")]
        if (not np.isfinite(observed[["net_return","gross_return","net_excess_return","cost","traded"]]).all().all()
                or not np.allclose(observed.net_return, observed.gross_return-observed.cost)
                or not np.allclose(observed.net_excess_return, observed.net_return-observed.risk_free)
                or not np.allclose(observed.cost, observed.traded*observed.cost_bps/10000)):
            raise ValueError(f"{name}: inconsistent published return accounting.")
        rows, paths, n, own, static = portfolio_metrics(m, dates, fees, fee, rf)
        scores.extend(dict(scenario=name, **row) for row in rows)
        for left, right in PAIRS:
            l, r = (paths[STRATEGIES[k], fee].iloc[:n] for k in (left, right))
            delta = pd.DataFrame({"net_return_diff": l.net_return-r.net_return,
                                  "gross_return_diff": l.gross_return-r.gross_return,
                                  "cost_saving": r.cost-l.cost})
            for row in paired_block_summary(delta, cfg["evaluation"], 12):
                details.append(dict(section="paired_bootstrap", scenario=name, scope="common_prefix",
                                    comparison=f"{STRATEGIES[left][0]}-{STRATEGIES[right][0]}",
                                    start=month_label(delta.index.min()), end=month_label(delta.index.max()), **row))
        p = paths[STRATEGIES[3],fee].iloc[:own[STRATEGIES[3]]]
        for rank, (d, val) in enumerate(p.net_excess_return.nlargest(3).items(), 1):
            details.append(dict(section="top_month", scenario=name, scope="D_own_prefix", rank=rank,
                                date=month_label(d), months=len(p), metric="net_excess_return", estimate=val))
        for s in STRATEGIES:
            for label, ix in (("2021-2025", dates.year < 2026), ("2026", dates.year == 2026)):
                vals = static[s].reindex(dates[ix]).dropna()
                details.append(dict(section="source_segment",scenario=name,scope=label,series=s,
                                    metric="mean_standalone_gross_common",estimate=vals.mean(),months=len(vals)))
        if name == "estimated-68-month":
            chart_paths, chart_n, chart_rf = paths, n, rf
    dest = Path(out)/"published_scenarios"
    dest.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".scenario-", dir=dest) as tmp:
        temp = Path(tmp)
        pd.DataFrame(scores).to_csv(temp/"scorecard.csv", index=False, encoding="utf-8-sig")
        pd.DataFrame(details).to_csv(temp/"attribution_and_bootstrap.csv", index=False, encoding="utf-8-sig")
        fig, (top, bot) = plt.subplots(2, 1, sharex=True, figsize=(9,5.7), layout="constrained",
                                       gridspec_kw={"height_ratios": [1.7, 1]})
        x = pd.DatetimeIndex([dates[0]-pd.DateOffset(months=1), *dates[:chart_n]])
        for label, color, ls, r in [
                *((label, color, ls, chart_paths[s,fee].net_return.iloc[:chart_n])
                  for s, label, color, ls in zip(STRATEGIES, NAMES, COLORS, ("-", "-", "--", "--"))),
                ("Cash", "#394954", ":", chart_rf.iloc[:chart_n])]:
            w = np.r_[1., (1+r).cumprod()]
            top.plot(x, w, c=color, ls=ls, lw=1.8, label=label)
            bot.plot(x, w/np.maximum.accumulate(w)-1, c=color, ls=ls, lw=1.6)
        top.set(title=f"C's published valuation scenario at {fee:g} bps ({chart_n} common months)",
                ylabel="Wealth per initial dollar")
        top.legend(frameon=False, fontsize=9, ncol=3)
        bot.set(title="Drawdown from the running peak", ylabel="Drawdown", xlabel="Holding month")
        bot.yaxis.set_major_formatter(PercentFormatter(1))
        loc = mdates.AutoDateLocator(minticks=5, maxticks=8)
        bot.xaxis.set_major_locator(loc)
        bot.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))
        for ax in (top,bot):
            ax.spines[["top","right"]].set_visible(False)
            ax.grid(axis="y", alpha=.2)
        fig.supxlabel("Conditional on the RFP, TBCP, NSTB and CNDA settlement and execution assumptions.",
                      fontsize=9)
        fig.savefig(temp/"estimated_performance.png", dpi=300)
        plt.close(fig)
        for f in temp.iterdir():
            f.replace(dest/f.name)


def run_evaluation(output_dir, config, mode):
    """Entry point used by the team's run.py for both dev and OOS runs."""
    out = Path(output_dir)
    period = config["periods"][mode]
    dates = pd.date_range(pd.Period(period["start"], "M").start_time,
                          pd.Period(period["end"], "M").start_time, freq="MS")
    fees = sorted(float(x) for x in config["portfolio"]["cost_bps_list"])
    primary = float(config["portfolio"]["primary_cost_bps"])
    pred = monthly_grid(pd.read_parquet(out/"predictions.parquet"), dates, ["date", "permno"], "predictions")
    monthly = monthly_grid(pd.read_csv(out/"monthly.csv"), dates, ["strategy", "cost_bps", "date"], "monthly")
    holdings = monthly_grid(pd.read_parquet(out/"holdings.parquet"), dates, ["strategy", "date", "permno"], "holdings")
    audit = monthly_grid(pd.read_csv(out/"data_audit.csv"), dates, ["date"], "audit").set_index("date").reindex(dates)
    fits = pd.read_csv(out/"model_fits.csv")
    counts = validate_inputs(pred, audit, fits, holdings, monthly, dates, fees, primary)
    forecasts, ic = forecast_metrics(pred, dates)
    portfolio, paths, n, own, static = portfolio_metrics(monthly, dates, fees, primary, audit.risk_free)
    score = pd.DataFrame(forecasts + portfolio)
    rows = attribution(holdings, ic, paths, dates, n, own, static, config["evaluation"], primary)
    # The audit describes A's panel; B's targets may include documented later repairs.
    for date in dates:
        rows.append(dict(section="monthly_forecast_diagnostics", date=month_label(date),
                         n_candidates=int(counts.at[date, "size"]), n_observed=int(counts.at[date, "count"]),
                         audit_observed=int(audit.at[date, "labeled_rows"]),
                         ridge_ic=ic.at[date, "pred_ridge"], huber_ic=ic.at[date, "pred_huber"]))
    # Stage all results first so a figure or validation failure leaves the prior run intact.
    with TemporaryDirectory(prefix=".evaluate-", dir=out) as tmp:
        temp = Path(tmp)
        score.to_csv(temp/"scorecard.csv", index=False, encoding="utf-8-sig")
        pd.DataFrame(rows).to_csv(temp/"attribution_and_bootstrap.csv", index=False, encoding="utf-8-sig")
        figs = temp/"figures"
        figs.mkdir()
        with plt.rc_context():
            make_figures(figs, ic, audit, counts, paths, dates, n, primary, fees, score)
        (out/"figures").mkdir(exist_ok=True)
        for path in sorted(temp.rglob("*")):
            if path.is_file():
                path.replace(out/path.relative_to(temp))
    print(f"{mode}: {len(pred):,} candidate rows; {int(counts['count'].sum()):,} labels; "
          f"common prefix {n}/{len(dates)} months; own prefixes {list(own.values())}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", "--output-dir", dest="output", type=Path, default=Path("work/results"))
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.json"))
    parser.add_argument("--mode", choices=["dev", "oos"], default="oos")
    parser.add_argument("--published-scenarios", type=Path, metavar="DIRECTORY",
                        help="Also check C's three published portfolio-level OOS scenarios separately.")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8-sig"))
    run_evaluation(args.output, config, args.mode)
    if args.published_scenarios:
        evaluate_published_scenarios(args.published_scenarios, args.output, config)
