"""Download the S&P 500 daily OHLCV training panel via yfinance.

No API credentials required. Saves a tidy long-format panel to
data/raw/sp500_panel.csv (date, Ticker, open, high, low, close, volume),
plus data/raw/constituents.json (sector and date added for each ticker).
The end date is always today, so the data never goes stale.

Usage:
    python scripts/download_data.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import json
from datetime import date, timedelta

from stock_predictor.data import download_price_panel, get_sp500_constituents

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
# the window rolls forward on its own: always up to today, so every retrain sees the newest data
START = "2013-01-01"
END = (date.today() + timedelta(days=1)).isoformat()


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    constituents = get_sp500_constituents()
    tickers = [c["symbol"] for c in constituents]
    # saves sectors and join dates next to the prices so the ranker can use them
    (RAW_DIR / "constituents.json").write_text(json.dumps(constituents, indent=1))
    print(f"Fetching {len(tickers)} tickers from {START} to {END}...")
    panel = download_price_panel(tickers, START, END)
    out_path = RAW_DIR / "sp500_panel.csv"
    panel.to_csv(out_path, index=False)
    print(f"Saved {panel.shape[0]} rows x {panel['Ticker'].nunique()} tickers to {out_path}")


if __name__ == "__main__":
    main()
