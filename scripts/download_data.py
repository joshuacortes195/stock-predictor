"""Download the S&P 500 daily OHLCV training panel via yfinance.

No API credentials required. Saves a tidy long-format panel to
data/raw/sp500_panel.csv (date, Ticker, open, high, low, close, volume, raw_close),
plus data/raw/constituents.json (sector and time in the index for each company).
The end date is always today unless --end says otherwise, so the data never goes stale.

Besides today's members it also pulls the companies that left the index since 2013,
so training isn't only made of survivors. A company that changed its ticker keeps its
whole time in the index (data/ticker_changes.csv), and a symbol that now belongs to a
different company gets thrown out. Bought out or bankrupt companies are mostly gone from
Yahoo, so the fix is partial.

Usage:
    python scripts/download_data.py
    python scripts/download_data.py --end 2026-12-05 --current old_constituents.json --out some_folder
    python scripts/download_data.py --by-ticker --no-company-check --min-rows 500   (the old rules)
"""

import argparse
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
    implausible_prices,
    load_panel,
    lookup_companies,
    membership_periods,
    wrong_companies,
)

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
START = "2013-01-01"
# a former ticker whose prices start this long after it joined is a different company reusing the symbol
REUSED_SYMBOL_DAYS = 60


# the old check, only looks at when prices start. used with --no-company-check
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


# yahoo deletes a company's whole history soon after it gets bought, so a stock that was in an earlier download and
# has nothing now keeps its earlier prices. files from before raw_close existed use the adjusted close for it
def fill_vanished(panel: pd.DataFrame, earlier: pd.DataFrame, tickers: list[str], end: str) -> tuple[pd.DataFrame, list[str]]:
    gone = sorted((set(tickers) & set(earlier["Ticker"])) - set(panel["Ticker"]))
    old = earlier[earlier["Ticker"].isin(gone) & (earlier["date"] < pd.Timestamp(end))].copy()
    if "raw_close" not in old:
        old["raw_close"] = old["close"]
    both = pd.concat([panel, old[panel.columns]], ignore_index=True)
    return both.sort_values(["Ticker", "date"]).reset_index(drop=True), gone


# decides which symbols stay and writes down who each one is. returns the prices, the company list and what got dropped
def choose_companies(panel: pd.DataFrame, current: list[dict], periods: dict, former: list[str], info: dict[str, dict],
                     check: bool = True) -> tuple[pd.DataFrame, list[dict], dict[str, str]]:
    have = set(panel["Ticker"])
    dropped: dict[str, str] = {}
    if check:
        # yahoo's company has to be the one that was in the index, and it has to trade like an index member
        asked = [t for t in former if t in have]
        dropped = implausible_prices(panel, periods, asked)
        for t, why in wrong_companies({t: info.get(t, {}).get("name") for t in asked}, periods, START).items():
            dropped[t] = "; ".join(filter(None, [why, dropped.get(t)]))
        kept = [t for t in asked if t not in dropped]
    else:
        panel = drop_reused_symbols(panel, periods, former)
        have = set(panel["Ticker"])
        # the old rules also left out anything yahoo had no sector for
        kept = [t for t in former if t in have and info.get(t, {}).get("sector")]
    panel = panel[panel["Ticker"].isin({c["symbol"] for c in current} | set(kept))]

    # sectors and time in the index, saved next to the prices so the ranker can use them
    companies = [{**c, "periods": periods.get(c["symbol"], [[c.get("date_added") or START, None]]), "current": True}
                 for c in current]
    companies += [{"symbol": t, "name": info[t].get("name") or t, "sector": info[t].get("sector") or "Unknown",
                   "date_added": None, "periods": periods[t], "current": False} for t in kept]
    return panel, companies, dropped


def main() -> None:
    ap = argparse.ArgumentParser()
    # the window rolls forward on its own: up to today by default, so every retrain sees the newest data
    ap.add_argument("--end", default=(date.today() + timedelta(days=1)).isoformat(), help="first day left out")
    ap.add_argument("--current", help="a saved constituents.json to take today's members from instead of wikipedia")
    ap.add_argument("--out", default=str(RAW_DIR))
    ap.add_argument("--fill-from", help="folder of an earlier download, for companies yahoo has deleted since")
    ap.add_argument("--by-ticker", action="store_true", help="old rule: a renamed company counts as a new one")
    ap.add_argument("--no-company-check", action="store_true", help="old rule: only look at when prices start")
    ap.add_argument("--min-rows", type=int, default=1, help="drop stocks with fewer days than this (was 500)")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    if args.current:
        keys = ("symbol", "name", "sector", "date_added")
        current = [{k: c.get(k) for k in keys} for c in json.loads(Path(args.current).read_text()) if c.get("current", True)]
    else:
        current = get_sp500_constituents()
    periods = membership_periods(current, follow_renames=not args.by_ticker)
    former = former_members(periods, START)
    tickers = [c["symbol"] for c in current] + former
    print(f"Fetching {len(current)} current + {len(former)} former tickers from {START} to {args.end}...")
    panel = download_price_panel(tickers, START, args.end, min_rows=args.min_rows)

    if args.fill_from:
        panel, filled = fill_vanished(panel, load_panel(str(Path(args.fill_from) / "sp500_panel.csv")), tickers, args.end)
        print(f"  kept from the earlier download: {', '.join(filled) or 'none'}")

    have = set(panel["Ticker"])
    info = lookup_companies([t for t in former if t in have])
    panel, companies, dropped = choose_companies(panel, current, periods, former, info, check=not args.no_company_check)
    for t, why in sorted(dropped.items()):
        print(f"  left out {t}: {why}")
    (out / "constituents.json").write_text(json.dumps(companies, indent=1))

    out_path = out / "sp500_panel.csv"
    panel.to_csv(out_path, index=False)
    print(f"Saved {panel.shape[0]} rows x {panel['Ticker'].nunique()} tickers to {out_path} "
          f"({sum(not c['current'] for c in companies)} former members with prices)")


if __name__ == "__main__":
    main()
