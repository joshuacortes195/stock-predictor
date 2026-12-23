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
    # a confirmed new ticker of a company the history knows is fine too (PSKY became SKYD)
    known |= {new for old, new in load_ticker_changes()[["old", "new"]].itertuples(index=False) if old in known}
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


PANEL_COLUMNS = ["date", "Ticker", "open", "high", "low", "close", "volume", "raw_close"]


# dividend adjusted prices like before, plus the real close, which is what dollar volume needs
def _adjusted(sub: pd.DataFrame) -> pd.DataFrame:
    sub = sub.copy()
    ratio = sub["Adj Close"] / sub["Close"]
    sub["raw_close"] = sub["Close"]
    for c in ("Open", "High", "Low", "Close"):
        sub[c] = sub[c] * ratio
    return sub.drop(columns="Adj Close")


def download_price_panel(
    tickers: list[str], start: str, end: str, min_rows: int = 500
) -> pd.DataFrame:
    """Download daily OHLCV for `tickers` and return a tidy long-format panel.

    Columns: date, Ticker, open, high, low, close, volume, raw_close. The
    first prices are adjusted for splits and dividends, raw_close only for
    splits. Tickers with fewer than min_rows days are dropped.
    """
    raw = yf.download(
        tickers, start=start, end=end, group_by="ticker",
        progress=False, auto_adjust=False, threads=True,
    )
    frames = []
    for ticker in raw.columns.get_level_values(0).unique():
        sub = _adjusted(raw[ticker].dropna(how="all"))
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
    panel = panel[PANEL_COLUMNS]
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


# spy's opens and the 13 week treasury yield, for the bar to beat and what cash would have earned
def fetch_benchmarks(start: str, end: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    out = []
    for sym, col, name in (("SPY", "Open", "open"), ("^IRX", "Close", "yield_pct")):
        raw = yf.download(sym, start=start, end=end, progress=False, auto_adjust=True)
        s = raw[col].squeeze().dropna()
        out.append(pd.DataFrame({"date": pd.to_datetime(s.index).tz_localize(None), name: s.to_numpy()}))
    return out[0], out[1]


# recent daily prices for a whole list of tickers in one batched download, for weekly ranking
def fetch_recent_panel(tickers: list[str], period: str = "2y") -> pd.DataFrame:
    raw = yf.download(
        tickers, period=period, group_by="ticker",
        progress=False, auto_adjust=False, threads=True,
    )
    frames = []
    for ticker in raw.columns.get_level_values(0).unique():
        sub = _adjusted(raw[ticker].dropna(how="all"))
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
    panel = panel[PANEL_COLUMNS]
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


# companies that kept trading under a new ticker, each one checked against sec records (source in the file).
# date is the first day under the new ticker
CHANGES_CSV = Path(__file__).resolve().parents[2] / "data" / "ticker_changes.csv"
# the history file and the real change can be a few days apart
CHANGE_SLACK = pd.Timedelta(days=10)


def load_ticker_changes(path: Path | None = None) -> pd.DataFrame:
    path = path or CHANGES_CSV
    if not path.exists():
        return pd.DataFrame(columns=["old", "new", "date", "company", "cik", "source"])
    return pd.read_csv(path, dtype=str).sort_values("date", kind="stable")


# moves one stretch in the index to the ticker the company trades under now, following chains like
# CBS > VIAC > PARA > PSKY > SKYD. when another company took over the old ticker the stretch gets split at the change
def follow_ticker_changes(ticker: str, start: str, end: str | None, changes: pd.DataFrame,
                          since: str | None = None) -> list[tuple[str, str, str | None]]:
    since = since or start
    later = changes[(changes["old"] == ticker) & (changes["date"] > since)]
    if later.empty:
        return [(ticker, start, end)]
    new, when = later.iloc[0]["new"], later.iloc[0]["date"]
    # out of the index by the time of the change, so the whole stretch belongs to the company that moved
    if end is not None and pd.Timestamp(end) <= pd.Timestamp(when) + CHANGE_SLACK:
        return follow_ticker_changes(new, start, end, changes, when)
    return (follow_ticker_changes(new, start, when, changes, when)
            + follow_ticker_changes(ticker, when, end, changes, when))


# glues stretches that touch or overlap, so a rename doesn't look like leaving and coming back
def _merge_periods(spans: list[list]) -> list[list]:
    out: list[list] = []
    for s, e in sorted(spans, key=lambda x: x[0]):
        if out and (out[-1][1] is None or pd.Timestamp(s) <= pd.Timestamp(out[-1][1]) + CHANGE_SLACK):
            out[-1][1] = None if e is None or out[-1][1] is None else max(e, out[-1][1])
        else:
            out.append([s, e])
    return out


# each ticker's time in the index as [start, end] pairs (end None = still in), history file plus today's list.
# renames are joined unless follow_renames is off, which gives the old by-ticker behaviour
def membership_periods(current: list[dict], history_path: Path = HISTORY_CSV, follow_renames: bool = True) -> dict[str, list[list]]:
    hist = pd.read_csv(history_path, dtype=str)
    hist["ticker"] = hist["ticker"].str.replace(".", "-", regex=False)
    last_update = max(hist["start_date"].max(), hist["end_date"].dropna().max())
    changes = load_ticker_changes() if follow_renames else None
    now = {c["symbol"]: c for c in current}
    periods: dict[str, list[list]] = {}
    for t, s, e in hist[["ticker", "start_date", "end_date"]].itertuples(index=False):
        e = None if pd.isna(e) else e
        pieces = follow_ticker_changes(t, s, e, changes) if follow_renames else [(t, s, e)]
        for pt, ps, pe in pieces:
            # still in according to the file but not on today's list, so it left after the file's last update
            if pe is None and pt not in now:
                pe = max(last_update, ps)
            periods.setdefault(pt, []).append([ps, pe])
    # joined after the file's last update
    for t, c in now.items():
        if not any(e is None for _, e in periods.get(t, [])):
            periods.setdefault(t, []).append([c.get("date_added") or last_update, None])
    return {t: _merge_periods(p) for t, p in periods.items()} if follow_renames else periods


# tickers that were in the index at some point since `since` but aren't anymore
def former_members(periods: dict[str, list[list]], since: str) -> list[str]:
    return sorted(t for t, ps in periods.items()
                  if all(e is not None for _, e in ps) and max(e for _, e in ps) >= since)


# sector and company name for tickers that aren't on wikipedia's list anymore, blank when yahoo doesn't know it
def lookup_companies(tickers: list[str]) -> dict[str, dict]:
    out = {}
    for t in tickers:
        try:
            info = yf.Ticker(t).get_info()
        except Exception:  # noqa: BLE001, a dead ticker just has no sector
            info = {}
        out[t] = {"sector": YAHOO_TO_GICS.get(info.get("sector")), "name": info.get("longName") or info.get("shortName")}
    return out


# ---------- is this really the company that was in the index? ----------

# who each ticker was on dated copies of wikipedia's list since 2013, with the sec's company id
COMPANIES_CSV = Path(__file__).resolve().parents[2] / "data" / "index_companies.csv"
# name differences looked at by hand: same company under another name, or a different company with a similar one
REVIEWED_CSV = Path(__file__).resolve().parents[2] / "data" / "reviewed_companies.csv"

# words too common in company names to tell two companies apart
_COMMON_WORDS = set("""inc incorporated corp corporation co company companies plc ltd limited nv sa ag lp llc the and of
group holding holdings trust class a b c common stock new international global american america united national general
first technologies technology systems services financial resources energy health healthcare brands industries
properties realty bancorp bancorporation communications solutions products laboratories pharmaceuticals petroleum oil gas bank banks insurance capital fund etf""".split())


# the words that make a company name its own
def _name_words(name: str) -> set[str]:
    words = re.sub(r"[^a-z0-9 ]", "", re.sub(r"[-/().,]", " ", name.lower().replace("&", ""))).split()
    return {w for w in words if w not in _COMMON_WORDS}


# true when two names share a word that isn't generic, or are the same once squeezed together
def same_company(a: str, b: str) -> bool:
    if _name_words(a) & _name_words(b):
        return True
    squeeze = [re.sub(r"[^a-z0-9]", "", x.lower()) for x in (a, b)]
    return squeeze[0] == squeeze[1]


# every name the index list used for the company behind a symbol, old tickers included, while it was in since `since`
def index_names(symbol: str, periods: list[list], companies: pd.DataFrame, changes: pd.DataFrame, since: str) -> set[str]:
    chain, todo = {symbol}, [symbol]
    while todo:
        for old in changes.loc[changes["new"] == todo.pop(), "old"]:
            if old not in chain:
                chain.add(old)
                todo.append(old)
    rows = companies[companies["ticker"].isin(chain) & (companies["last_seen"] >= since)]
    names = set()
    for r in rows.itertuples(index=False):
        # only lists from when this company was in, a ticker can belong to someone else before and after
        if any(r.last_seen >= s and (e is None or r.first_seen <= e) for s, e in periods):
            names |= set(r.names.split("|"))
    # the confirmed renames spell out who became who
    return names | set(changes.loc[changes["new"].isin(chain), "company"])


# symbols whose yahoo company isn't the one that was in the index, with the reason. this is what catches a reused
# symbol even when the new company's prices go back far enough. a symbol nobody can vouch for counts as wrong
def wrong_companies(yahoo_names: dict[str, str | None], periods: dict[str, list[list]], since: str,
                    companies: pd.DataFrame | None = None, changes: pd.DataFrame | None = None,
                    reviewed: pd.DataFrame | None = None) -> dict[str, str]:
    companies = pd.read_csv(COMPANIES_CSV, dtype=str) if companies is None else companies
    changes = load_ticker_changes() if changes is None else changes
    reviewed = pd.read_csv(REVIEWED_CSV, dtype=str) if reviewed is None else reviewed
    verdict = {r.symbol: (r.yahoo_name, r.same == "yes") for r in reviewed.dropna(subset=["yahoo_name"]).itertuples(index=False)}
    bad = {}
    for t, name in yahoo_names.items():
        was = index_names(t, periods[t], companies, changes, since)
        ok = bool(name) and any(same_company(name, w) for w in was)
        # a check by hand wins, as long as yahoo still shows the company that was checked
        if name and t in verdict and same_company(name, verdict[t][0]):
            ok = verdict[t][1]
        if not ok:
            bad[t] = f"yahoo has {name or 'no name'}, the index had {' / '.join(sorted(was)) or 'no name on file'}"
    return bad


# true for the rows from a symbol's time in the index
def in_index_rows(rows: pd.DataFrame, periods: list[list]) -> pd.Series:
    inside = pd.Series(False, index=rows.index)
    for s, e in periods:
        inside |= (rows["date"] >= pd.Timestamp(s)) & (rows["date"] <= (pd.Timestamp(e) if e else pd.Timestamp.max))
    return inside


# symbols that barely trade while supposedly in the s&p 500, or have prices no real stock has. a second net
# under the name check that needs nothing but the prices
MIN_INDEX_DOLLARS, MAX_PRICE = 10e6, 1e6


def implausible_prices(panel: pd.DataFrame, periods: dict[str, list[list]], symbols: list[str]) -> dict[str, str]:
    bad = {}
    price = panel["raw_close"] if "raw_close" in panel else panel["close"]
    p = panel.assign(dollars=price * panel["volume"])
    for t, g in p[p["Ticker"].isin(symbols)].groupby("Ticker"):
        inside = in_index_rows(g, periods[t])
        # prices only start after it left, so they're of no use and most likely someone else's
        if not inside.any():
            bad[t] = "no prices from its time in the index"
            continue
        typical, top = g.loc[inside, "dollars"].median(), g.loc[inside, "close"].max()
        if typical < MIN_INDEX_DOLLARS:
            bad[t] = f"only ${typical / 1e6:.1f}M a day while in the index"
        elif top > MAX_PRICE:
            bad[t] = f"adjusted price of {top:,.0f} while in the index"
    return bad
