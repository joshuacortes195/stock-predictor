"""trains the weekly ranker and backtests it honestly against simple baselines

steps:
  1. weekly table from the downloaded panel (run scripts/download_data.py first)
  2. walk forward test of every candidate on the selection years, refitting every 6 months on older data only
  3. the candidate with the best after cost sharpe on the selection years is the pick
  4. every candidate is run once on the holdout years, which played no part in choosing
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
import yfinance as yf

from stock_predictor.data import fetch_market_context, load_panel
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
    weekly_frame,
)

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
# selection years pick the model, holdout years only get looked at once at the end
SELECTION_START, HOLDOUT_START = "2018-01-01", "2024-01-01"


# spy's open to open return over the same weeks the bot holds, the bar to beat
def spy_weekly(start: str, end: str, rebal: pd.DatetimeIndex) -> pd.Series:
    raw = yf.download("SPY", start=start, end=end, progress=False, auto_adjust=True)
    opens = raw["Open"].squeeze()
    opens.index = pd.to_datetime(opens.index).tz_localize(None)
    entry = opens.shift(-1)
    at = entry.reindex(rebal)
    return (at.shift(-1) / at - 1).dropna()


# builds the weekly table (what gets scored and backtested) and, with every_day, the daily one the model trains on
def load_weekly(every_day: bool = False) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame | None]:
    panel = load_panel(str(RAW / "sp500_panel.csv"))
    constituents = json.loads((RAW / "constituents.json").read_text())
    start, end = str(panel["date"].min().date()), str((panel["date"].max() + pd.Timedelta(days=1)).date())
    print(f"market context and spy {start}..{end}")
    market = fetch_market_context(start=start, end=end)
    print("daily features...")
    daily = daily_features(panel, market)
    print("weekly table...")
    w = weekly_frame(daily, constituents)
    spy = spy_weekly(start, end, rebalance_dates(daily["date"]))
    print(f"  {len(w)} rows, {w['date'].nunique()} weeks, {w['Ticker'].nunique()} tickers")
    d = None
    if every_day:
        print("daily table...")
        d = weekly_frame(daily, constituents, every_day=True)
        print(f"  {len(d)} rows, {d['date'].nunique()} days")
    return w, spy, d


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--every-day", action="store_true", help="train on a row for every trading day")
    args = ap.parse_args()
    w, spy, d = load_weekly(every_day=args.every_day)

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
            bt = backtest(part, "_s", spy=spy)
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
    joblib.dump(rr.live, ROOT / "models" / "ranker.joblib")
    joblib.dump(rr.lagged, ROOT / "models" / "ranker_lagged.joblib")

    # weekly holdout curve of the pick next to spy and the equal weight s&p, for charts
    c = curves[pick]
    pd.DataFrame({
        "date": c.index.strftime("%Y-%m-%d"),
        "model": (1 + c["portfolio"]).cumprod().round(4),
        "spy": (1 + c["spy"].fillna(0)).cumprod().round(4),
        "equal_weight": (1 + c["equal_weight"]).cumprod().round(4),
    }).to_csv(ROOT / "models" / "ranker_holdout_curve.csv", index=False)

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
    (ROOT / "models" / "ranker_metrics.json").write_text(json.dumps(metrics, indent=2))
    print("saved models/ranker.joblib, ranker_lagged.joblib, ranker_metrics.json, ranker_holdout_curve.csv")


if __name__ == "__main__":
    main()
