"""Download the S&P 500 daily OHLCV training panel via yfinance.

No API credentials required. Saves a tidy long-format panel to
data/raw/sp500_panel.csv (date, Ticker, open, high, low, close, volume),
plus data/raw/constituents.json (sector and time in the index for each ticker).
The end date is always today, so the data never goes stale.

Besides today's members it also pulls the stocks that left the index since 2013,
so training isn't only made of survivors. Yahoo still has prices for some of them
(the ones that dropped out but kept trading). Bought out or bankrupt companies are
gone from Yahoo, so the fix is partial.

Usage:
    python scripts/download_data.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import json
from datetime import date, timedelta

import pandas as pd

from stock_predictor.data import (
    download_price_panel,
    former_members,
    get_sp500_constituents,
    lookup_sectors,
    membership_periods,
)

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
# the window rolls forward on its own: always up to today, so every retrain sees the newest data
START = "2013-01-01"
END = (date.today() + timedelta(days=1)).isoformat()
# a former ticker whose prices start this long after it joined is a different company reusing the symbol
REUSED_SYMBOL_DAYS = 60


# drops former tickers whose yahoo prices don't go back to when they were in the index
def drop_reused_symbols(panel: pd.DataFrame, periods: dict, former: list[str]) -> pd.DataFrame:
    first = panel.groupby("Ticker")["date"].min()
    bad = []
    for t in former:
        if t not in first.index:
            continue
        joined = max(pd.Timestamp(min(s for s, _ in periods[t])), pd.Timestamp(START))
        if first[t] > joined + pd.Timedelta(days=REUSED_SYMBOL_DAYS):
            bad.append(t)
    return panel[~panel["Ticker"].isin(bad)]


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    current = get_sp500_constituents()
    periods = membership_periods(current)
    former = former_members(periods, START)
    tickers = [c["symbol"] for c in current] + former
    print(f"Fetching {len(current)} current + {len(former)} former tickers from {START} to {END}...")
    panel = download_price_panel(tickers, START, END)
    panel = drop_reused_symbols(panel, periods, former)

    # former members need a sector from yahoo, the ones it doesn't know get left out
    have = set(panel["Ticker"])
    sectors = lookup_sectors([t for t in former if t in have])
    kept = [t for t, s in sectors.items() if s]
    panel = panel[panel["Ticker"].isin(set(c["symbol"] for c in current) | set(kept))]

    # sectors and time in the index, saved next to the prices so the ranker can use them
    constituents = [{**c, "periods": periods.get(c["symbol"], [[c.get("date_added") or START, None]]), "current": True}
                    for c in current]
    constituents += [{"symbol": t, "name": t, "sector": sectors[t], "date_added": None,
                      "periods": periods[t], "current": False} for t in kept]
    (RAW_DIR / "constituents.json").write_text(json.dumps(constituents, indent=1))

    out_path = RAW_DIR / "sp500_panel.csv"
    panel.to_csv(out_path, index=False)
    print(f"Saved {panel.shape[0]} rows x {panel['Ticker'].nunique()} tickers to {out_path} "
          f"({len(kept)} former members with prices and a sector)")


if __name__ == "__main__":
    main()
