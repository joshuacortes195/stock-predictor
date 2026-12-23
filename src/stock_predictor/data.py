"""Data acquisition: S&P 500 ticker list + historical OHLCV panel via yfinance.

Originally the plan was to train on Kaggle's camnugent/sandp500 dataset, but no
Kaggle API credentials were available in this environment. yfinance covers the
same ticker universe with a longer, more current history and needs no auth,
so it's used for both training-data acquisition and live inference (see
scripts/download_data.py and the Flask API in api/app.py).
"""

from __future__ import annotations

import io
import logging
import re
import time
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf
from yfinance.exceptions import YFRateLimitError

# module logger for the warnings in this file
logger = logging.getLogger(__name__)

WIKI_SP500_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
_BROWSER_HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}

# Fallback list (large/liquid names) used only if the Wikipedia fetch fails.
# Sector is a best-effort GICS sector for this small fallback set only — the
# normal path reads the real sector straight from the Wikipedia table.
_FALLBACK_TICKERS = [
    ("AAPL", "Information Technology"), ("MSFT", "Information Technology"),
    ("GOOGL", "Communication Services"), ("AMZN", "Consumer Discretionary"),
    ("NVDA", "Information Technology"), ("META", "Communication Services"),
    ("TSLA", "Consumer Discretionary"), ("AVGO", "Information Technology"),
    ("ORCL", "Information Technology"), ("CRM", "Information Technology"),
    ("ADBE", "Information Technology"), ("AMD", "Information Technology"),
    ("QCOM", "Information Technology"), ("CSCO", "Information Technology"),
    ("INTC", "Information Technology"), ("IBM", "Information Technology"),
    ("TXN", "Information Technology"), ("INTU", "Information Technology"),
    ("NOW", "Information Technology"), ("JPM", "Financials"), ("V", "Financials"),
    ("MA", "Financials"), ("UNH", "Health Care"), ("HD", "Consumer Discretionary"),
    ("PG", "Consumer Staples"), ("JNJ", "Health Care"), ("XOM", "Energy"),
    ("KO", "Consumer Staples"), ("PEP", "Consumer Staples"), ("WMT", "Consumer Staples"),
]


# the same yahoo-style symbol check the api uses, so a bad cell on wikipedia never reaches a download
TICKER_RE = re.compile(r"^\^?[A-Z0-9][A-Z0-9.\-=]{0,9}$")


# keeps wikipedia's rows only when the symbol looks real and the index history knows it, or it joined
# after the history file's last update (those are the new members the file can't list yet)
def _trusted_constituents(rows: list[dict], history_path: Path) -> list[dict]:
    rows = [r for r in rows if TICKER_RE.fullmatch(r["symbol"])]
    if not history_path.exists():
        return rows
    hist = pd.read_csv(history_path, dtype=str)
    known = set(hist["ticker"].str.replace(".", "-", regex=False))
    last_update = max(hist["start_date"].max(), hist["end_date"].dropna().max())
    kept = [r for r in rows if r["symbol"] in known or (r["date_added"] or "") > last_update]
    # says what got dropped so a rename the history file hasn't caught up with shows in the logs
    dropped = sorted({r["symbol"] for r in rows} - {r["symbol"] for r in kept})
    if dropped:
        logger.warning("left out of the s&p 500 list, not in the index history: %s", ", ".join(dropped))
    return kept


def get_sp500_constituents() -> list[dict[str, str]]:
    """Current S&P 500 constituents from Wikipedia as
    [{symbol, name, sector}, ...], alphabetical by symbol (yfinance ticker
    format). Sector is the GICS Sector Wikipedia tracks for index membership.
    Rows with a malformed symbol, or a symbol the index history has never seen
    that didn't join after the history's last update, are dropped."""
    try:
        resp = requests.get(WIKI_SP500_URL, headers=_BROWSER_HEADERS, timeout=15)
        resp.raise_for_status()
        table = pd.read_html(io.StringIO(resp.text))[0]
        # date added is kept so training only counts a stock once it actually joined the index
        added = pd.to_datetime(table["Date added"], errors="coerce").dt.strftime("%Y-%m-%d")
        out = [
            {"symbol": str(sym).replace(".", "-"), "name": str(name), "sector": str(sector),
             "date_added": None if pd.isna(d) else str(d)}
            for sym, name, sector, d in zip(table["Symbol"], table["Security"], table["GICS Sector"], added)
        ]
        out = _trusted_constituents(out, HISTORY_CSV)
    except Exception:
        out = [{"symbol": t, "name": t, "sector": s, "date_added": None} for t, s in _FALLBACK_TICKERS]
    return sorted(out, key=lambda c: c["symbol"])


def get_sp500_tickers() -> list[str]:
    """Current S&P 500 constituent symbols (yfinance ticker format)."""
    return [c["symbol"] for c in get_sp500_constituents()]


def download_price_panel(
    tickers: list[str], start: str, end: str, min_rows: int = 500
) -> pd.DataFrame:
    """Download daily OHLCV for `tickers` and return a tidy long-format panel.

    Columns: date, Ticker, open, high, low, close, volume. Tickers with too
    little history (e.g. recent IPOs) are dropped so every name in the panel
    has enough data for lag/rolling features.
    """
    raw = yf.download(
        tickers, start=start, end=end, group_by="ticker",
        progress=False, auto_adjust=True, threads=True,
    )
    frames = []
    for ticker in raw.columns.get_level_values(0).unique():
        sub = raw[ticker].dropna(how="all")
        if len(sub) < min_rows:
            continue
        sub = sub.copy()
        sub["Ticker"] = ticker
        frames.append(sub.reset_index())

    panel = pd.concat(frames, ignore_index=True)
    panel = panel.rename(columns={
        "Date": "date", "Open": "open", "High": "high",
        "Low": "low", "Close": "close", "Volume": "volume",
    })
    panel = panel[["date", "Ticker", "open", "high", "low", "close", "volume"]]
    panel = panel.dropna(subset=["open", "high", "low", "close"])
    return panel.sort_values(["Ticker", "date"]).reset_index(drop=True)


def load_panel(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["date"])
    return df.sort_values(["Ticker", "date"]).reset_index(drop=True)


def fetch_market_context(
    start: str | None = None, end: str | None = None, period: str | None = None
) -> pd.DataFrame:
    """Daily S&P 500 index close + VIX close, for the market-context features.

    Both series come from yfinance like everything else, so the same function
    serves training (start/end) and live inference (period). Columns:
    date, mkt_close, vix_close.
    """
    kwargs = {"start": start, "end": end} if start else {"period": period or "9mo"}
    raw = yf.download(
        ["^GSPC", "^VIX"], group_by="ticker", progress=False,
        auto_adjust=True, threads=True, **kwargs,
    )
    closes = pd.DataFrame({
        "mkt_close": raw["^GSPC"]["Close"],
        "vix_close": raw["^VIX"]["Close"],
    }).dropna().reset_index()
    closes = closes.rename(columns={closes.columns[0]: "date"})
    closes["date"] = pd.to_datetime(closes["date"]).dt.tz_localize(None)
    return closes.sort_values("date").reset_index(drop=True)


# rate limits and network trouble, the ones that should stay a 502 and not look like a bad symbol
def _is_transient(exc: Exception) -> bool:
    if isinstance(exc, (YFRateLimitError, requests.RequestException, OSError)):
        return True
    return "429" in str(exc) or "too many requests" in str(exc).lower()


def fetch_recent_ohlcv(ticker: str, period: str = "9mo", attempts: int = 3, base_delay: float = 0.6) -> pd.DataFrame:
    """Recent daily OHLCV for a single ticker, for live inference.

    ~9 months comfortably covers the 20-trading-day rolling windows the
    feature pipeline needs, for any ticker a user requests — not just ones
    seen during training.
    """
    # yahoo answers an unknown symbol with an empty frame or an odd yfinance error,
    # so those get a few quick retries and then become a ValueError (a 400 for the user)
    hist = None
    for attempt in range(attempts):
        try:
            hist = yf.Ticker(ticker).history(period=period, auto_adjust=True)
        except Exception as exc:
            # rate limits and network errors go straight up so the api can say try again later
            if _is_transient(exc):
                raise
            hist = None
        # yahoo sometimes ends with a day that has no prices yet, and one blank close breaks the whole answer
        if hist is not None and not hist.empty:
            hist = hist.dropna(subset=["Open", "High", "Low", "Close"])
        if hist is not None and not hist.empty:
            break
        if attempt < attempts - 1:
            time.sleep(base_delay * (attempt + 1))
    if hist is None or hist.empty:
        raise ValueError(f"No data returned for ticker '{ticker}' — check the symbol.")
    hist = hist.reset_index()
    hist = hist.rename(columns={
        "Date": "date", "Open": "open", "High": "high",
        "Low": "low", "Close": "close", "Volume": "volume",
    })
    hist["date"] = pd.to_datetime(hist["date"]).dt.tz_localize(None)
    hist["Ticker"] = ticker.upper()
    return hist[["date", "Ticker", "open", "high", "low", "close", "volume"]]


# recent daily prices for a whole list of tickers in one batched download, for weekly ranking
def fetch_recent_panel(tickers: list[str], period: str = "2y") -> pd.DataFrame:
    raw = yf.download(
        tickers, period=period, group_by="ticker",
        progress=False, auto_adjust=True, threads=True,
    )
    frames = []
    for ticker in raw.columns.get_level_values(0).unique():
        sub = raw[ticker].dropna(how="all")
        if sub.empty:
            continue
        sub = sub.reset_index()
        sub["Ticker"] = ticker
        frames.append(sub)
    if not frames:
        raise ValueError("No price data came back for any ticker.")
    panel = pd.concat(frames, ignore_index=True).rename(columns={
        "Date": "date", "Open": "open", "High": "high",
        "Low": "low", "Close": "close", "Volume": "volume",
    })
    panel["date"] = pd.to_datetime(panel["date"]).dt.tz_localize(None)
    panel = panel[["date", "Ticker", "open", "high", "low", "close", "volume"]]
    panel = panel.dropna(subset=["open", "close"])
    return panel.sort_values(["Ticker", "date"]).reset_index(drop=True)


# ---------- index history, so training also sees the stocks that later left the s&p 500 ----------

# every stretch each ticker spent in the s&p 500 since 1996, from github.com/fja05680/sp500 (MIT)
HISTORY_CSV = Path(__file__).resolve().parents[2] / "data" / "sp500_history.csv"

# yahoo's sector names, turned into the gics names wikipedia uses for current members
YAHOO_TO_GICS = {
    "Technology": "Information Technology", "Healthcare": "Health Care",
    "Financial Services": "Financials", "Consumer Cyclical": "Consumer Discretionary",
    "Consumer Defensive": "Consumer Staples", "Basic Materials": "Materials",
    "Communication Services": "Communication Services", "Energy": "Energy",
    "Industrials": "Industrials", "Real Estate": "Real Estate", "Utilities": "Utilities",
}


# each ticker's time in the index as [start, end] pairs (end None = still in), history file plus today's list
def membership_periods(current: list[dict], history_path: Path = HISTORY_CSV) -> dict[str, list[list]]:
    hist = pd.read_csv(history_path, dtype=str)
    hist["ticker"] = hist["ticker"].str.replace(".", "-", regex=False)
    last_update = max(hist["start_date"].max(), hist["end_date"].dropna().max())
    now = {c["symbol"]: c for c in current}
    periods: dict[str, list[list]] = {}
    for t, s, e in hist[["ticker", "start_date", "end_date"]].itertuples(index=False):
        e = None if pd.isna(e) else e
        # still in according to the file but not on today's list, so it left after the file's last update
        if e is None and t not in now:
            e = last_update
        periods.setdefault(t, []).append([s, e])
    # joined after the file's last update
    for t, c in now.items():
        if not any(e is None for _, e in periods.get(t, [])):
            periods.setdefault(t, []).append([c.get("date_added") or last_update, None])
    return periods


# tickers that were in the index at some point since `since` but aren't anymore
def former_members(periods: dict[str, list[list]], since: str) -> list[str]:
    return sorted(t for t, ps in periods.items()
                  if all(e is not None for _, e in ps) and max(e for _, e in ps) >= since)


# gics sector for tickers that aren't on wikipedia's list anymore, None when yahoo doesn't know it
def lookup_sectors(tickers: list[str]) -> dict[str, str | None]:
    out = {}
    for t in tickers:
        try:
            out[t] = YAHOO_TO_GICS.get(yf.Ticker(t).get_info().get("sector"))
        except Exception:  # noqa: BLE001, a dead ticker just has no sector
            out[t] = None
    return out
