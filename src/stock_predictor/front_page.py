"""what the app opens on: this week's top 20 and the honest backtest that goes next to it

the api and scripts/save_front_page.py both build their answer here, so the saved copy and the live one
always have the same shape and the same numbers.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .data import fetch_market_context, fetch_recent_panel, get_sp500_constituents
from .plain_reasons import plain_reason
from .ranking import RankerModel, daily_features, latest_cross_section, rank_universe

# the seed tests, written by scripts/measure_ranker.py
RESULTS_DIR = Path(__file__).resolve().parents[2] / "data" / "snapshots"
TOP_N = 20
# the price history was repaired after this day. a model whose training stops before it learned from the old prices
REPAIRED_AFTER = "2026-12-04"


# the last day whose closing prices are final. today only counts once the market has been shut for half an hour
def last_closed_day(now: pd.Timestamp | None = None) -> pd.Timestamp:
    ny = (now or pd.Timestamp.now(tz="America/New_York")).tz_convert("America/New_York")
    day = ny.tz_localize(None).normalize()
    return day if (ny.hour, ny.minute) >= (16, 30) else day - pd.Timedelta(days=1)


# ranks the whole s&p 500 from fresh closing prices. fetch wraps each download, the api passes its retry in here
def build_ranking(ranker: RankerModel, fetch=lambda get: get(), now: pd.Timestamp | None = None) -> dict:
    constituents = get_sp500_constituents()
    panel = fetch(lambda: fetch_recent_panel([c["symbol"] for c in constituents], period="2y"))
    market = fetch(lambda: fetch_market_context(period="2y"))
    # half a day of trading looks like a quiet day to the model, so an unfinished day is left out
    last = last_closed_day(now)
    panel, market = panel[panel["date"] <= last], market[market["date"] <= last]
    ranked = rank_universe(ranker, latest_cross_section(daily_features(panel, market), constituents))
    names = {c["symbol"]: c["name"] for c in constituents}
    return {
        "as_of_date": str(ranked["date"].max().date()),
        "total": int(len(ranked)),
        "rows": [{
            "ticker": r.Ticker, "name": names.get(r.Ticker, r.Ticker), "rank": int(r.rank),
            "percentile": round(float(r.percentile), 4), "sector": str(r.sector), "reasons": [plain_reason(x) for x in r.reasons],
        } for r in ranked.itertuples()],
    }


# the newest seed test of this exact recipe (same kind of model, same inputs), or nothing when there isn't one.
# a new recipe never gets to borrow the old one's numbers
def backtest_summary(ranker: RankerModel, folder: Path = RESULTS_DIR) -> dict | None:
    for path in sorted(folder.glob("*.results.json"), reverse=True):
        test = json.loads(path.read_text())
        if test["model"] != ranker.kind or test.get("features") != ranker.features:
            continue
        return {
            "tested_on": test["data"],
            "runs": len(test["seeds"].split(",")),
            "periods": [_period(r) for r in test["results"].values()],
        }
    return None


# the few numbers the page shows for one stretch of years
def _period(r: dict) -> dict:
    return {
        "dates": r["dates"],
        "annual_return": r["annual_return"],
        "spy_annual_return": r["spy"]["annual_return"],
        "max_drawdown": r["max_drawdown"]["mean"],
        "spy_max_drawdown": r["spy"]["max_drawdown"],
        "sharpe_over_cash": r["sharpe_over_cash"]["mean"],
        "spy_sharpe_over_cash": r["spy"]["sharpe_over_cash"],
        "gap_to_spy": {k: r["gap_to_spy"][k] for k in ("gap_per_year", "low", "high")},
        "runs_behind_spy": r["runs_behind_spy"],
    }


# which model did the ranking, and how its recipe did in testing
def model_info(ranker: RankerModel, folder: Path = RESULTS_DIR) -> dict:
    return {
        "trained_through": ranker.train_end,
        "before_price_repair": (ranker.train_end or "") < REPAIRED_AFTER,
        "backtest": backtest_summary(ranker, folder),
    }
