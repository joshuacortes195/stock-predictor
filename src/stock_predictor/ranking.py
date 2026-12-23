"""weekly ranker: scores every s&p 500 stock each week so the best looking ones can be held for the next week

v1 asked "will this one stock go up". this asks "which stocks will do better than the others next week",
which is the question a portfolio actually needs answered and the one a model has a better shot at.

timing matches how the paper bot trades: the ranking is made from the friday close, the bot buys at
monday's open and sells at the next monday's open. the label is that exact open to open return.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# per stock features, each one turned into a 0 centered rank against the other stocks that week
STOCK_FEATURES = [
    "r_5", "r_21", "r_63", "r_126", "r_252",
    "mom_12_1", "mom_6_1",
    "vol_21", "vol_63", "down_vol_63", "max_ret_21",
    "dist_high_252", "dist_low_252", "sma_50", "sma_200",
    "rsi_14", "vol_ratio_5_63", "dollar_vol_63",
    "beta_252", "idio_vol_63",
    "sector_rel_21", "sector_rel_63",
]
# market mood, the same for every stock in a week, lets the trees learn what works in calm vs scary markets
MARKET_FEATURES = ["mkt_r_21", "mkt_vol_21", "vix_close", "vix_chg_21"]
FEATURES = STOCK_FEATURES + MARKET_FEATURES + ["sector"]

# plain words for each feature, used for the "why" next to each pick
FEATURE_LABELS = {
    "r_5": "last week's return", "r_21": "1-month return", "r_63": "3-month return",
    "r_126": "6-month return", "r_252": "12-month return",
    "mom_12_1": "12-month momentum", "mom_6_1": "6-month momentum",
    "vol_21": "1-month volatility", "vol_63": "3-month volatility",
    "down_vol_63": "downside volatility", "max_ret_21": "biggest daily jump this month",
    "dist_high_252": "distance from 52-week high", "dist_low_252": "distance from 52-week low",
    "sma_50": "price vs 50-day average", "sma_200": "price vs 200-day average",
    "rsi_14": "RSI", "vol_ratio_5_63": "trading volume vs normal", "dollar_vol_63": "company size (dollar volume)",
    "beta_252": "market beta", "idio_vol_63": "stock-specific volatility",
    "sector_rel_21": "1-month return vs its sector", "sector_rel_63": "3-month return vs its sector",
    "mkt_r_21": "market's 1-month return", "mkt_vol_21": "market volatility",
    "vix_close": "VIX level", "vix_chg_21": "VIX change", "sector": "sector",
}


# ---------- features ----------

# rolling stat per ticker, so windows never cross from one stock into another
def _roll(s: pd.Series, by: pd.Series, n: int, how: str) -> pd.Series:
    return s.groupby(by, sort=False).transform(lambda x: getattr(x.rolling(n, min_periods=n), how)())


# market features from the s&p index and vix closes
def market_features(market: pd.DataFrame) -> pd.DataFrame:
    m = market.sort_values("date").copy()
    m["mkt_ret"] = m["mkt_close"].pct_change()
    m["mkt_r_21"] = m["mkt_close"].pct_change(21)
    m["mkt_vol_21"] = m["mkt_ret"].rolling(21).std()
    m["vix_chg_21"] = m["vix_close"].pct_change(21)
    return m[["date", "mkt_ret", "mkt_r_21", "mkt_vol_21", "vix_close", "vix_chg_21"]]


# every daily feature for every ticker, only using prices up to that day's close.
# real_dollars=False goes back to dollar volume on dividend adjusted prices, which leaked later dividends a little
def daily_features(panel: pd.DataFrame, market: pd.DataFrame, real_dollars: bool = True) -> pd.DataFrame:
    df = panel.sort_values(["Ticker", "date"]).reset_index(drop=True).copy()
    df["date"] = pd.to_datetime(df["date"]).astype("datetime64[ns]")
    mk = market_features(market).assign(date=lambda x: pd.to_datetime(x["date"]).astype("datetime64[ns]"))
    df = df.merge(mk, on="date", how="left")
    t, c, v = df["Ticker"], df["close"], df["volume"]
    g = df.groupby("Ticker", sort=False)

    # returns over a week, a month, a quarter, half a year and a year
    ret = g["close"].pct_change()
    df["ret"] = ret
    for n in (5, 21, 63, 126, 252):
        df[f"r_{n}"] = g["close"].pct_change(n)
    # momentum that skips the most recent month, the classic version
    month_ago = g["close"].shift(21)
    df["mom_12_1"] = month_ago / g["close"].shift(252) - 1
    df["mom_6_1"] = month_ago / g["close"].shift(126) - 1

    # how bumpy the ride has been
    df["vol_21"] = _roll(ret, t, 21, "std")
    df["vol_63"] = _roll(ret, t, 63, "std")
    df["down_vol_63"] = _roll(ret.clip(upper=0), t, 63, "std")
    df["max_ret_21"] = _roll(ret, t, 21, "max")

    # where the price sits vs its range and its averages
    df["dist_high_252"] = c / _roll(c, t, 252, "max") - 1
    df["dist_low_252"] = c / _roll(c, t, 252, "min") - 1
    df["sma_50"] = c / _roll(c, t, 50, "mean") - 1
    df["sma_200"] = c / _roll(c, t, 200, "mean") - 1

    # rsi over 14 days
    delta = g["close"].diff()
    gain = _roll(delta.clip(lower=0), t, 14, "mean")
    loss = _roll((-delta).clip(lower=0), t, 14, "mean")
    df["rsi_14"] = 100 - 100 / (1 + gain / loss.replace(0, np.nan))

    # volume lately vs normal, and size as average dollars traded a day
    df["vol_ratio_5_63"] = _roll(v, t, 5, "mean") / _roll(v, t, 63, "mean")
    paid = df["raw_close"] if real_dollars and "raw_close" in df else c
    df["dollar_vol_63"] = np.log1p(_roll(paid * v, t, 63, "mean"))

    # beta to the market over a year, and how much the stock moves on its own
    m = df["mkt_ret"]
    cov = _roll(ret * m, t, 252, "mean") - _roll(ret, t, 252, "mean") * _roll(m, t, 252, "mean")
    var = _roll(m * m, t, 252, "mean") - _roll(m, t, 252, "mean") ** 2
    df["beta_252"] = cov / var.replace(0, np.nan)
    df["idio_vol_63"] = _roll(ret - df["beta_252"] * m, t, 63, "std")

    # tomorrow's open, which is when an order placed tonight fills. used for the label only, never as a feature
    df["entry_open"] = g["open"].shift(-1)
    return df


# what a stock that was bought really made when its price for the normal sell day is missing: sold at the first open
# within 10 trading days after that day, or at the last close it ever had when trading stopped for good.
# only the backtest uses this, training still skips those rows
def _held_return(w: pd.DataFrame, daily: pd.DataFrame, days: pd.DatetimeIndex) -> pd.Series:
    out = w["fwd_ret"].copy()
    # the newest week has no sell day yet, so there's nothing to fill
    gaps = w[out.isna() & w["entry_open"].notna() & w["label_end"].notna()]
    prices = {t: g.set_index("date") for t, g in daily[daily["Ticker"].isin(gaps["Ticker"])].groupby("Ticker")}
    pos = {d: i for i, d in enumerate(days)}
    for i, row in gaps.iterrows():
        p = prices[row["Ticker"]]
        # the buy has to happen on the very next trading day, otherwise it never happened
        after = p.index[p.index > row["date"]]
        if not len(after) or after[0] != days[pos[row["date"]] + 1]:
            continue
        sell = pos[row["label_end"]]
        back = after[(after >= row["label_end"]) & (after <= days[min(sell + 10, len(days) - 1)])]
        price = p["open"][back[0]] if len(back) else p["close"][after[after < row["label_end"]][-1]]
        out[i] = price / row["entry_open"] - 1
    return out


# the day each week's ranking is made: the last trading day of each calendar week
def rebalance_dates(dates: pd.Series) -> pd.DatetimeIndex:
    d = pd.Series(pd.to_datetime(pd.Series(dates).unique())).sort_values()
    iso = d.dt.isocalendar()
    return pd.DatetimeIndex(d.groupby([iso["year"].values, iso["week"].values]).max().sort_values().values)


# ranks, sector comparisons and sector labels within one week's group of stocks
def _cross_sectional(w: pd.DataFrame) -> pd.DataFrame:
    w = w.copy()
    # how a stock did vs the middle of its own sector
    for n in (21, 63):
        med = w.groupby(["date", "sector"])[f"r_{n}"].transform("median")
        w[f"sector_rel_{n}"] = w[f"r_{n}"] - med
    # every stock feature becomes its rank that week, so a calm year and a wild year look alike to the model
    for f in STOCK_FEATURES:
        w[f] = w.groupby("date")[f].rank(pct=True) - 0.5
    w["sector"] = pd.Categorical(w["sector"], categories=SECTORS)
    return w


SECTORS = [
    "Communication Services", "Consumer Discretionary", "Consumer Staples", "Energy", "Financials",
    "Health Care", "Industrials", "Information Technology", "Materials", "Real Estate", "Utilities", "Unknown",
]


# sector and time in the index for each ticker, from the saved constituents list
def _sector_map(constituents: list[dict]) -> tuple[dict, pd.DataFrame]:
    sectors = {c["symbol"]: (c.get("sector") if c.get("sector") in SECTORS else "Unknown") for c in constituents}
    rows = []
    for c in constituents:
        # older lists only have a join date, which means in from then on
        spans = c.get("periods") or [[c.get("date_added"), None]]
        rows += [(c["symbol"], pd.Timestamp(s) if s else pd.Timestamp.min, pd.Timestamp(e) if e else pd.Timestamp.max)
                 for s, e in spans]
    return sectors, pd.DataFrame(rows, columns=["Ticker", "start", "end"])


# keeps only the weeks each stock was actually in the s&p 500, so future winners don't sneak in early
# and stocks that later got dropped still show up while they were in
def _in_index(w: pd.DataFrame, spans: pd.DataFrame) -> pd.DataFrame:
    m = w[["Ticker", "date"]].reset_index().merge(spans, on="Ticker", how="left")
    known = m["start"].notna()
    inside = ~known | ((m["date"] >= m["start"]) & (m["date"] <= m["end"]))
    keep = m.loc[inside, "index"].unique()
    return w.loc[w.index.isin(keep)]


# trading days a daily row's label covers, about one week like the real trades
HOLD_DAYS = 5


# the training table: one row per stock per week (or per trading day with every_day), with features and
# the return over the week that followed. the daily version is what lets the model learn something new every night
def weekly_frame(daily: pd.DataFrame, constituents: list[dict], every_day: bool = False) -> pd.DataFrame:
    sectors, spans = _sector_map(constituents)
    days = pd.DatetimeIndex(sorted(daily["date"].unique()))
    rebal = days if every_day else rebalance_dates(daily["date"])
    w = daily[daily["date"].isin(rebal)].sort_values(["Ticker", "date"]).copy()

    # label: buy at the open after this ranking, sell at the open after the next one (a week of trading days later)
    k = HOLD_DAYS if every_day else 1
    nxt = pd.Series(rebal[k:], index=rebal[:-k])
    w["next_rebal"] = w["date"].map(nxt)
    gw = w.groupby("Ticker", sort=False)
    next_date = gw["date"].shift(-k)
    next_entry = gw["entry_open"].shift(-k)
    ok = next_date.eq(w["next_rebal"])
    w["fwd_ret"] = np.where(ok, next_entry / w["entry_open"] - 1, np.nan)
    # the day the label is finally known: the open where the trade gets sold
    w["label_end"] = w["next_rebal"].map(pd.Series(days[1:], index=days[:-1]))

    w = _in_index(w, spans)
    w["held_ret"] = _held_return(w, daily, days)
    # needs about 3 months of history before a stock can be ranked
    w = w[w["r_63"].notna()].copy()
    w["sector"] = w["Ticker"].map(sectors).fillna("Unknown")
    # the real 3 month volatility, kept before the features become ranks
    w["raw_vol_63"] = w["vol_63"]
    w = _cross_sectional(w)
    # target: where next week's return landed among all stocks that week, centered on 0
    w["target"] = w.groupby("date")["fwd_ret"].rank(pct=True) - 0.5
    # second target divides by volatility first, so a calm stock's steady gain counts as much as a wild one's
    risk_adj = w["fwd_ret"] / (w["raw_vol_63"] * np.sqrt(5))
    w["target_risk"] = risk_adj.groupby(w["date"]).rank(pct=True) - 0.5
    return w.reset_index(drop=True)


# the latest week only, for live ranking (no label needed)
def latest_cross_section(daily: pd.DataFrame, constituents: list[dict]) -> pd.DataFrame:
    sectors, _ = _sector_map(constituents)
    last = daily["date"].max()
    w = daily[daily["date"] == last].copy()
    w = w[w["r_63"].notna()]
    w["sector"] = w["Ticker"].map(sectors).fillna("Unknown")
    return _cross_sectional(w).reset_index(drop=True)


# ---------- models ----------

# lgbm_blend is two regressors, one on raw return and one on risk adjusted return, ranks averaged
MODEL_KINDS = ("lgbm_regressor", "lgbm_blend", "lgbm_lambdarank", "ridge")


@dataclass
class RankerModel:
    """one trained ranker plus what it was trained on, saved with joblib"""

    kind: str = "lgbm_blend"
    features: list[str] = field(default_factory=lambda: list(FEATURES))
    train_start: str | None = None
    train_end: str | None = None
    n_train_rows: int = 0
    model: object = None
    seed: int = 42

    # builds the untrained model for this kind
    def _new(self):
        if self.kind == "ridge":
            from sklearn.linear_model import Ridge
            return Ridge(alpha=10.0)
        import lightgbm as lgb
        # small, heavily regularized trees, stock returns are mostly noise
        params = dict(
            n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=1000,
            subsample=0.7, subsample_freq=1, colsample_bytree=0.7, reg_lambda=10.0,
            random_state=self.seed, verbose=-1, n_jobs=-1,
        )
        if self.kind == "lgbm_lambdarank":
            return lgb.LGBMRanker(objective="lambdarank", lambdarank_truncation_level=50, **params)
        return lgb.LGBMRegressor(**params)

    # ridge can't take a sector category or blanks, so it gets sector flags and zeros
    def _matrix(self, df: pd.DataFrame) -> pd.DataFrame:
        X = df[self.features]
        if self.kind == "ridge":
            num = X.drop(columns=["sector"]).fillna(0.0)
            # market features are on their own scales, so they're clipped to a sane range
            for f in MARKET_FEATURES:
                num[f] = num[f].clip(-1, 1) if f != "vix_close" else (num[f] - 20) / 10
            dummies = pd.get_dummies(X["sector"], prefix="sec", dtype=float)
            return pd.concat([num, dummies], axis=1)
        return X

    # trains on labeled weekly rows
    def fit(self, df: pd.DataFrame) -> "RankerModel":
        df = df[df["target"].notna()].sort_values(["date", "Ticker"])
        self.model = self._new()
        X, y = self._matrix(df), df["target"]
        if self.kind == "lgbm_blend":
            # the second model learns the risk adjusted version of the same week
            second = self._new()
            second.fit(X, df["target_risk"].fillna(0.0))
            self.model.fit(X, y)
            self.model = (self.model, second)
        elif self.kind == "lgbm_lambdarank":
            # lambdarank wants whole number grades, so each week's stocks are split into 5 buckets
            grade = np.clip(((df["target"] + 0.5) * 5).astype(int), 0, 4)
            self.model.fit(X, grade, group=df.groupby("date", sort=True).size().to_numpy())
        else:
            self.model.fit(X, y)
        self.train_start = str(df["date"].min().date())
        self.train_end = str(df["date"].max().date())
        self.n_train_rows = int(len(df))
        return self

    # higher score = expected to beat more of the other stocks next week
    def score(self, df: pd.DataFrame) -> np.ndarray:
        X = self._matrix(df)
        if self.kind == "lgbm_blend":
            # each model's scores become ranks within their week, then the two ranks get averaged
            by = df["date"].to_numpy()
            ranks = [pd.Series(m.predict(X), index=df.index).groupby(by).rank(pct=True) for m in self.model]
            return np.asarray((ranks[0] + ranks[1]) / 2 - 0.5, dtype=float)
        return np.asarray(self.model.predict(X), dtype=float)

    # the three features that pushed each stock's score up the most, in plain words
    def reasons(self, df: pd.DataFrame, top: int = 3) -> list[list[str]]:
        if self.kind == "ridge":
            contrib = self._matrix(df).to_numpy() * self.model.coef_
            names = list(self._matrix(df).columns)
        elif self.kind == "lgbm_blend":
            # both models' pushes, averaged
            X = self._matrix(df)
            contrib = sum(m.predict(X, pred_contrib=True)[:, :-1] for m in self.model) / 2
            names = self.features
        else:
            contrib = self.model.predict(self._matrix(df), pred_contrib=True)[:, :-1]
            names = self.features
        out = []
        for i, row in enumerate(contrib):
            picks = []
            for j in np.argsort(row)[::-1]:
                if row[j] <= 0 or len(picks) >= top:
                    break
                name = names[j]
                # market mood is the same for every stock, so it never explains why one stock beats another
                if name in MARKET_FEATURES:
                    continue
                base = name if name in FEATURE_LABELS else "sector"
                # the sector itself gets named, e.g. "Energy sector"
                if base == "sector":
                    picks.append(f"{df.iloc[i]['sector']} sector")
                    continue
                value = df.iloc[i][base] if base in STOCK_FEATURES else None
                level = "" if value is None or pd.isna(value) else (" (high vs peers)" if value > 0 else " (low vs peers)")
                picks.append(FEATURE_LABELS.get(base, base) + level)
            out.append(picks)
        return out


# simple one-feature rankers the model has to beat, if it can't it isn't worth using
FACTOR_BASELINES = {
    "momentum_12_1": lambda w: w["mom_12_1"],
    "short_term_reversal": lambda w: -w["r_5"],
    "low_volatility": lambda w: -w["vol_63"],
}


# ---------- walk forward testing ----------

# labeled weeks in order
def labeled_dates(w: pd.DataFrame) -> list[pd.Timestamp]:
    return sorted(w.loc[w["fwd_ret"].notna(), "date"].unique())


# training rows whose result was already known on a given night. a row's label is only known once
# its sell open has happened, so the week right before a ranking never sneaks into training
def train_rows_known_by(t: pd.DataFrame, when: pd.Timestamp) -> pd.DataFrame:
    return t[(t["label_end"] <= when) & t["target"].notna()]


# training rows allowed when predicting the week at position i (i past the end means everything known)
def train_rows_before(w: pd.DataFrame, dates: list, i: int) -> pd.DataFrame:
    return train_rows_known_by(w, dates[i] if i < len(dates) else pd.Timestamp.max)


# out of sample scores for every week from test_start on, refitting every refit_weeks with only older data
def walk_forward_scores(w: pd.DataFrame, kind: str, test_start: str, refit_weeks: int = 26,
                        train_weeks: int | None = None, train_on: pd.DataFrame | None = None,
                        seed: int = 42) -> pd.Series:
    # trains on train_on (like the daily table) when given, and always scores the weekly rows
    t = w if train_on is None else train_on
    all_dates = sorted(w["date"].unique())
    test_idx = [i for i, d in enumerate(all_dates) if d >= pd.Timestamp(test_start)]
    out = pd.Series(np.nan, index=w.index)
    for b in range(0, len(test_idx), refit_weeks):
        block = test_idx[b:b + refit_weeks]
        train = train_rows_known_by(t, all_dates[block[0]])
        if train_weeks:
            train = train[train["date"] > all_dates[max(0, block[0] - train_weeks)]]
        model = RankerModel(kind=kind, seed=seed).fit(train)
        mask = w["date"].isin([all_dates[i] for i in block])
        out[mask] = model.score(w[mask])
    return out


# ---------- portfolio rules (the same ones the paper bot uses) ----------

# picks this week's holdings: keep what's still near the top, fill up from the top, cap each sector
def select_portfolio(ranked: pd.DataFrame, held: set[str] | None = None, n: int = 20, sector_cap: int = 8,
                     keep_rank: int = 40, exclude: set[str] | None = None) -> list[str]:
    held, exclude = held or set(), exclude or set()
    r = ranked.sort_values("score", ascending=False).reset_index(drop=True)
    r["rank"] = np.arange(1, len(r) + 1)
    chosen: list[str] = []
    per_sector: dict[str, int] = {}

    # adds a stock if its sector still has room
    def take(row) -> None:
        sec = str(row["sector"])
        if per_sector.get(sec, 0) < sector_cap and len(chosen) < n:
            chosen.append(row["Ticker"])
            per_sector[sec] = per_sector.get(sec, 0) + 1

    # held stocks that are still in the top keep_rank stay, which cuts down on pointless trading
    for _, row in r[r["Ticker"].isin(held) & (r["rank"] <= keep_rank)].iterrows():
        take(row)
    # new buys come from the top, skipping anything excluded (like an earnings report next week)
    for _, row in r.iterrows():
        if len(chosen) >= n:
            break
        if row["Ticker"] not in chosen and row["Ticker"] not in exclude:
            take(row)
    return chosen


# what cash earned each week, from the 13 week treasury yield on ranking night
def weekly_cash(yields: pd.DataFrame, rebal: pd.DatetimeIndex) -> pd.Series:
    y = yields.set_index("date")["yield_pct"].sort_index().reindex(rebal, method="ffill")
    return (y / 100).clip(lower=0) / 52


# weekly results of following the rules, after trading costs, next to the benchmarks
def backtest(w: pd.DataFrame, score_col: str, n: int = 20, sector_cap: int = 8, keep_rank: int = 40,
             cost_bps: float = 5.0, spy: pd.Series | None = None, cash: pd.Series | None = None,
             missing_as_flat: bool = False) -> pd.DataFrame:
    rows, held = [], set()
    for d, week in w[w[score_col].notna()].groupby("date", sort=True):
        # the newest weeks have no results yet, so they can't count as a flat week
        if week["fwd_ret"].isna().all():
            continue
        week = week.rename(columns={score_col: "score"})
        picks = select_portfolio(week[["Ticker", "score", "sector"]], held, n, sector_cap, keep_rank)
        # a pick with no price on its sell day gets what it was last worth. missing_as_flat is the old way, 0%
        rets = week.set_index("Ticker")["fwd_ret" if missing_as_flat or "held_ret" not in week else "held_ret"]
        # still blank means it couldn't be bought at all that week, so that share sat in cash
        port = float(np.nanmean([rets.get(p, np.nan) if pd.notna(rets.get(p, np.nan)) else 0.0 for p in picks]))
        # turnover: share of the portfolio swapped, each swap is a sell and a buy
        changed = len(set(picks) - held) if held else len(picks)
        turnover = changed / n
        cost = turnover * 2 * cost_bps / 1e4 if held else cost_bps / 1e4
        held = set(picks)
        rows.append({
            "date": d, "portfolio": port - cost, "gross": port, "turnover": turnover,
            "equal_weight": float(week["fwd_ret"].mean()),
            "spy": float(spy.get(d, np.nan)) if spy is not None else np.nan,
            "cash": float(cash.get(d, np.nan)) if cash is not None else np.nan,
            "no_sell_price": sum(pd.isna(week.set_index("Ticker")["fwd_ret"].get(p, np.nan)) for p in picks),
            "ic": week["score"].corr(week["fwd_ret"], method="spearman"),
            "top_decile": float(week.loc[week["score"] >= week["score"].quantile(0.9), "fwd_ret"].mean()),
            "bottom_decile": float(week.loc[week["score"] <= week["score"].quantile(0.1), "fwd_ret"].mean()),
        })
    return pd.DataFrame(rows).dropna(subset=["portfolio"])


# annual return, volatility, sharpe and worst drop for a weekly return series.
# with cash given it also has the sharpe over what treasury bills paid, which is the real one
def perf(r: pd.Series, cash: pd.Series | None = None) -> dict:
    r = r.dropna()
    if r.empty:
        return {}
    curve = (1 + r).cumprod()
    years = len(r) / 52
    over = (r - cash.reindex(r.index)).dropna() if cash is not None else pd.Series(dtype=float)
    extra = {"sharpe_over_cash": float(over.mean() / over.std() * np.sqrt(52))} if len(over) > 1 and over.std() > 0 else {}
    return {
        "total_return": float(curve.iloc[-1] - 1),
        "annual_return": float(curve.iloc[-1] ** (1 / years) - 1),
        "annual_volatility": float(r.std() * np.sqrt(52)),
        "sharpe": float(r.mean() / r.std() * np.sqrt(52)) if r.std() > 0 else 0.0,
        "max_drawdown": float((curve / curve.cummax() - 1).min()),
        "weeks": int(len(r)),
        **extra,
    }


# everything worth reporting about one backtest
def summarize_backtest(bt: pd.DataFrame) -> dict:
    ic = bt["ic"].dropna()
    spread = bt["top_decile"] - bt["bottom_decile"]
    cash = bt["cash"] if "cash" in bt and bt["cash"].notna().any() else None
    out = {
        "weeks": int(len(bt)),
        "date_range": [str(bt["date"].min().date()), str(bt["date"].max().date())],
        "ic_mean": float(ic.mean()),
        "ic_tstat": float(ic.mean() / ic.std() * np.sqrt(len(ic))) if ic.std() > 0 else 0.0,
        "ic_positive_weeks": float((ic > 0).mean()),
        "top_minus_bottom_decile_weekly": float(spread.mean()),
        "avg_turnover": float(bt["turnover"].mean()),
        "portfolio": perf(bt["portfolio"], cash),
        "portfolio_before_costs": perf(bt["gross"], cash),
        "equal_weight_universe": perf(bt["equal_weight"], cash),
        "beats_spy_weeks": float((bt["portfolio"] > bt["spy"]).mean()) if bt["spy"].notna().any() else None,
    }
    if bt["spy"].notna().any():
        out["spy"] = perf(bt["spy"], cash)
    return out


# how sure the yearly gap between two weekly return series is. reshuffles the weeks in 4 week chunks thousands of
# times (chunks keep nearby weeks together) and gives the middle 95% of the gaps, plus how often it was 0 or less
def bootstrap_gap(a: pd.Series, b: pd.Series, block: int = 4, draws: int = 10_000, seed: int = 0) -> dict:
    gap = (a - b).dropna().to_numpy()
    n = len(gap)
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n, size=(draws, -(-n // block)))
    # the end wraps around to the start so every week is equally likely to be picked
    idx = (starts[:, :, None] + np.arange(block)).reshape(draws, -1)[:, :n] % n
    means = gap[idx].mean(axis=1) * 52
    lo, hi = np.percentile(means, [2.5, 97.5])
    return {"gap_per_year": float(gap.mean() * 52), "low": float(lo), "high": float(hi),
            "share_at_or_below_zero": float((means <= 0).mean())}


# ---------- weekly retraining with a fair promotion check ----------

# mean weekly rank correlation between a model's scores and what actually happened
def mean_ic(model: RankerModel, rows: pd.DataFrame) -> float:
    s = pd.Series(model.score(rows), index=rows.index)
    ics = [s[g.index].corr(g["fwd_ret"], method="spearman") for _, g in rows.groupby("date")]
    return float(np.nanmean(ics))


@dataclass
class RetrainResult:
    promoted: bool
    reason: str
    challenger_ic: float
    champion_ic: float | None
    check_weeks: list[str]
    lagged: RankerModel
    live: RankerModel


# trains this week's challenger and decides if it replaces the live model.
# both get judged on the last check_weeks weeks, which neither one trained on, so the comparison is fair.
# the winner is then refit on everything up to now so the live model always has the newest data.
def retrain_and_compare(w: pd.DataFrame, champion_lagged: RankerModel | None, kind: str = "lgbm_blend",
                        check_weeks: int = 13, stale_weeks: int = 26, train_on: pd.DataFrame | None = None) -> RetrainResult:
    # trains on train_on (like the daily table) when given, and always checks on the weekly rows
    t = w if train_on is None else train_on
    dates = labeled_dates(w)
    all_dates = sorted(w["date"].unique())
    check = dates[-check_weeks:]
    lagged = RankerModel(kind=kind).fit(train_rows_known_by(t, check[0]))
    rows = w[w["date"].isin(check) & w["fwd_ret"].notna()]
    ch_ic = mean_ic(lagged, rows)

    champ_ic, promoted, reason = None, True, "no live model yet"
    if champion_lagged is not None:
        if pd.Timestamp(champion_lagged.train_end) >= check[0]:
            reason = "live model saw the check weeks, so the newer one takes over"
        else:
            champ_ic = mean_ic(champion_lagged, rows)
            age = len([d for d in all_dates if d > pd.Timestamp(champion_lagged.train_end)])
            if ch_ic > champ_ic:
                reason = f"challenger IC {ch_ic:.4f} beat live {champ_ic:.4f}"
            elif age > stale_weeks + check_weeks and ch_ic > 0:
                reason = f"live model is {age} weeks old and the challenger still has a positive IC"
            else:
                promoted, reason = False, f"live IC {champ_ic:.4f} held off challenger {ch_ic:.4f}"

    # the version that trades: same recipe, trained on everything with a known label
    live = RankerModel(kind=kind).fit(train_rows_known_by(t, pd.Timestamp.max))
    return RetrainResult(promoted, reason, ch_ic, champ_ic, [str(d.date()) for d in check], lagged, live)


# this week's full ranking with a plain reason for each stock
def rank_universe(model: RankerModel, cross_section: pd.DataFrame) -> pd.DataFrame:
    cs = cross_section.copy()
    cs["score"] = model.score(cs)
    cs = cs.sort_values("score", ascending=False).reset_index(drop=True)
    cs["rank"] = np.arange(1, len(cs) + 1)
    cs["percentile"] = 1 - (cs["rank"] - 1) / len(cs)
    cs["reasons"] = model.reasons(cs)
    return cs[["Ticker", "date", "rank", "percentile", "score", "sector", "reasons"]]
