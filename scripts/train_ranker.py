"""trains the weekly ranker and backtests it honestly against simple baselines

steps:
  1. weekly table from the downloaded panel (run scripts/download_data.py first)
  2. walk forward test of every candidate on the selection years, refitting every 6 months on older data only
  3. the candidate with the best after cost sharpe on the selection years is the pick
  4. every candidate is also run on the later years (2024 on). they played no part in this choice, but they've been
     looked at many times by now, so they're not a clean holdout anymore
  5. the pick is trained on everything and saved, along with its lagged twin for future promotion checks

Usage:
    python scripts/train_ranker.py              (trains on one row per stock per week)
    python scripts/train_ranker.py --every-day  (trains on one row per stock per trading day, so it can learn nightly)
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import joblib
import pandas as pd

from stock_predictor.data import fetch_benchmarks, fetch_market_context, load_panel
from stock_predictor.ranking import (
    FACTOR_BASELINES,
    FEATURES,
    MODEL_KINDS,
    backtest,
    daily_features,
    rebalance_dates,
    retrain_and_compare,
    summarize_backtest,
    walk_forward_scores,
    weekly_cash,
    weekly_frame,
)

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
# selection years pick the model, the later years are only reported
SELECTION_START, HOLDOUT_START = "2018-01-01", "2024-01-01"


# spy's open to open return over the same weeks the bot holds, the bar to beat
def spy_weekly(spy_opens: pd.DataFrame, rebal: pd.DatetimeIndex) -> pd.Series:
    entry = spy_opens.set_index("date")["open"].sort_index().shift(-1)
    at = entry.reindex(rebal)
    return (at.shift(-1) / at - 1).dropna()


# the market, spy and treasury numbers: from the folder when it's a frozen snapshot, fresh from yahoo when it isn't
def load_context(folder: Path, start: str, end: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    files = [folder / f for f in ("market.csv", "spy.csv", "cash.csv")]
    if all(f.exists() for f in files):
        return tuple(pd.read_csv(f, parse_dates=["date"]) for f in files)
    print(f"market context and spy {start}..{end}")
    return (fetch_market_context(start=start, end=end), *fetch_benchmarks(start, end))


# everything a backtest needs: the weekly table (what gets scored), spy and cash per week and, with every_day,
# the daily table the model trains on
def load_tables(every_day: bool = False, folder: Path = RAW) -> dict:
    panel = load_panel(str(folder / "sp500_panel.csv"))
    constituents = json.loads((folder / "constituents.json").read_text())
    start, end = str(panel["date"].min().date()), str((panel["date"].max() + pd.Timedelta(days=1)).date())
    market, spy_opens, yields = load_context(folder, start, end)
    print("daily features...")
    daily = daily_features(panel, market)
    print("weekly table...")
    w = weekly_frame(daily, constituents)
    rebal = rebalance_dates(daily["date"])
    print(f"  {len(w)} rows, {w['date'].nunique()} weeks, {w['Ticker'].nunique()} tickers")
    d = None
    if every_day:
        print("daily table...")
        d = weekly_frame(daily, constituents, every_day=True)
        print(f"  {len(d)} rows, {d['date'].nunique()} days")
    return {"weekly": w, "spy": spy_weekly(spy_opens, rebal), "cash": weekly_cash(yields, rebal), "daily": d}


# the short version the retrain scripts use
def load_weekly(every_day: bool = False) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame | None]:
    t = load_tables(every_day)
    return t["weekly"], t["spy"], t["daily"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--every-day", action="store_true", help="train on a row for every trading day")
    ap.add_argument("--data", default=str(RAW), help="folder with the panel, like a frozen snapshot")
    ap.add_argument("--out", default=str(ROOT / "models"), help="where the models and metrics go")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t = load_tables(every_day=args.every_day, folder=Path(args.data))
    w, spy, cash, d = t["weekly"], t["spy"], t["cash"], t["daily"]

    # out of sample scores for every model and baseline, selection and holdout years alike
    scores = {}
    for kind in MODEL_KINDS:
        print(f"walk forward: {kind}")
        scores[kind] = walk_forward_scores(w, kind, SELECTION_START, train_on=d)
    for name, fn in FACTOR_BASELINES.items():
        scores[name] = fn(w).where(w["date"] >= pd.Timestamp(SELECTION_START))

    results, curves = {}, {}
    for name, s in scores.items():
        w["_s"] = s
        results[name] = {}
        for period, lo, hi in (("selection", SELECTION_START, HOLDOUT_START), ("holdout", HOLDOUT_START, None)):
            part = w[(w["date"] >= pd.Timestamp(lo)) & ((w["date"] < pd.Timestamp(hi)) if hi else True)]
            bt = backtest(part, "_s", spy=spy, cash=cash)
            results[name][period] = summarize_backtest(bt)
            if period == "holdout":
                curves[name] = bt.set_index("date")
        sel, hold = results[name]["selection"], results[name]["holdout"]
        print(f"  {name:22s} selection IC {sel['ic_mean']:+.4f} sharpe {sel['portfolio']['sharpe']:.2f} | "
              f"holdout IC {hold['ic_mean']:+.4f} sharpe {hold['portfolio']['sharpe']:.2f} "
              f"ann {hold['portfolio']['annual_return']:+.1%} vs spy {hold.get('spy', {}).get('annual_return', float('nan')):+.1%}")
    w = w.drop(columns="_s")

    # the pick is decided on the selection years only, by after cost sharpe
    pick = max(MODEL_KINDS, key=lambda k: results[k]["selection"]["portfolio"]["sharpe"])
    print(f"selected: {pick}")

    # trains the live model and its lagged twin, both saved for the weekly promotion check
    rr = retrain_and_compare(w, None, kind=pick, train_on=d)
    joblib.dump(rr.live, out / "ranker.joblib")
    joblib.dump(rr.lagged, out / "ranker_lagged.joblib")

    # weekly holdout curve of the pick next to spy and the equal weight s&p, for charts
    c = curves[pick]
    pd.DataFrame({
        "date": c.index.strftime("%Y-%m-%d"),
        "model": (1 + c["portfolio"]).cumprod().round(4),
        "spy": (1 + c["spy"].fillna(0)).cumprod().round(4),
        "equal_weight": (1 + c["equal_weight"]).cumprod().round(4),
    }).to_csv(out / "ranker_holdout_curve.csv", index=False)

    metrics = {
        "trained_on": str(pd.Timestamp.today().date()),
        "features": FEATURES,
        "selection_rule": "highest after-cost Sharpe of the top-20 weekly portfolio, walk-forward on the selection years",
        "selection_period": [SELECTION_START, HOLDOUT_START],
        "holdout_period_start": HOLDOUT_START,
        "portfolio_rules": {"stocks": 20, "sector_cap": 8, "keep_if_rank_within": 40, "cost_bps_per_side": 5,
                            "refit_every_weeks": 26, "trade": "Friday close ranking, buy Monday open, sell next Monday open"},
        "selected_model": pick,
        "training_rows": "daily" if args.every_day else "weekly",
        "live_model": {"train_start": rr.live.train_start, "train_end": rr.live.train_end, "rows": rr.live.n_train_rows},
        "lagged_check": {"weeks": rr.check_weeks, "ic": rr.challenger_ic},
        "results": results,
    }
    (out / "ranker_metrics.json").write_text(json.dumps(metrics, indent=2))
    print(f"saved ranker.joblib, ranker_lagged.joblib, ranker_metrics.json and ranker_holdout_curve.csv to {out}")


if __name__ == "__main__":
    main()
