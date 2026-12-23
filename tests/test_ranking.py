import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from stock_predictor.ranking import (
    STOCK_FEATURES,
    RankerModel,
    daily_features,
    latest_cross_section,
    rank_universe,
    rebalance_dates,
    retrain_and_compare,
    select_portfolio,
    train_rows_before,
    weekly_frame,
)

SECTORS = ["Information Technology", "Energy", "Financials", "Health Care"]


# made up prices for a handful of tickers over a few years of business days
def _panel(n_days=700, n_tickers=12, seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2020-01-01", periods=n_days)
    rows = []
    for k in range(n_tickers):
        close = 50 * np.exp(np.cumsum(rng.normal(0, 0.02, n_days)))
        opens = close * (1 + rng.normal(0, 0.005, n_days))
        for i, d in enumerate(dates):
            rows.append({"date": d, "Ticker": f"T{k:02d}", "open": opens[i], "high": close[i] * 1.01,
                         "low": close[i] * 0.99, "close": close[i], "volume": 1e6 * (1 + rng.random())})
    market = pd.DataFrame({"date": dates, "mkt_close": 3000 * np.exp(np.cumsum(rng.normal(0, 0.01, n_days))),
                           "vix_close": 20 + rng.normal(0, 2, n_days)})
    cons = [{"symbol": f"T{k:02d}", "sector": SECTORS[k % 4], "date_added": None} for k in range(n_tickers)]
    return pd.DataFrame(rows), market, cons


@pytest.fixture(scope="module")
def data():
    panel, market, cons = _panel()
    daily = daily_features(panel, market)
    return panel, market, cons, daily, weekly_frame(daily, cons)


def test_features_never_look_ahead(data):
    """changing every price after a date must not change any feature on that date"""
    panel, market, cons, daily, _ = data
    cut = panel["date"].unique()[400]
    future = panel["date"] > cut
    changed = panel.copy()
    changed.loc[future, ["open", "close", "volume"]] *= 3.0
    after = daily_features(changed, market)
    cols = [c for c in STOCK_FEATURES if c in daily.columns and not c.startswith("sector_rel")]
    a = daily[daily["date"] <= cut][cols].reset_index(drop=True)
    b = after[after["date"] <= cut][cols].reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b)


def test_label_is_open_to_open_over_the_next_week(data):
    """the label is the monday open after this ranking to the monday open after the next one"""
    panel, _, _, _, w = data
    row = w[w["fwd_ret"].notna()].iloc[50]
    p = panel[panel["Ticker"] == row["Ticker"]].set_index("date").sort_index()
    rebal = rebalance_dates(panel["date"])
    nxt = rebal[rebal.get_loc(row["date"]) + 1]
    buy = p["open"][p.index > row["date"]].iloc[0]
    sell = p["open"][p.index > nxt].iloc[0]
    assert row["fwd_ret"] == pytest.approx(sell / buy - 1)


def test_last_weeks_have_no_label(data):
    """the newest week can't have a label yet, the prices it needs don't exist"""
    _, _, _, _, w = data
    last = w["date"].max()
    assert w.loc[w["date"] == last, "fwd_ret"].isna().all()


def test_stock_only_counts_after_joining_the_index():
    panel, market, cons = _panel(n_days=400, n_tickers=6)
    cons[0]["date_added"] = "2021-01-04"
    w = weekly_frame(daily_features(panel, market), cons)
    assert w.loc[w["Ticker"] == "T00", "date"].min() >= pd.Timestamp("2021-01-04")
    assert w.loc[w["Ticker"] == "T01", "date"].min() < pd.Timestamp("2021-01-04")


def test_stock_drops_out_after_leaving_the_index():
    """a stock that left the s&p 500 counts while it was in, and not after"""
    panel, market, cons = _panel(n_days=400, n_tickers=6)
    cons[0]["periods"] = [["2020-01-01", "2020-09-30"], ["2021-03-01", None]]
    w = weekly_frame(daily_features(panel, market), cons)
    d = w.loc[w["Ticker"] == "T00", "date"]
    assert not d.between("2020-10-01", "2021-02-28").any()
    assert (d <= "2020-09-30").any() and (d >= "2021-03-01").any()


def test_membership_periods_merge_history_with_todays_list(tmp_path):
    from stock_predictor.data import former_members, membership_periods

    f = tmp_path / "h.csv"
    f.write_text("ticker,start_date,end_date\nAAA,2000-01-03,\nBBB,2005-01-03,2015-06-01\n"
                 "CCC,2010-01-04,\nBRK.B,2010-02-16,\nOLD,2001-01-02,2010-01-04\n")
    current = [{"symbol": "AAA"}, {"symbol": "BRK-B"}, {"symbol": "NEW", "date_added": "2026-11-02"}]
    p = membership_periods(current, f)
    assert p["AAA"] == [["2000-01-03", None]]
    assert p["BRK-B"] == [["2010-02-16", None]]
    # gone from today's list, so it left after the file's last update
    assert p["CCC"] == [["2010-01-04", "2015-06-01"]]
    assert p["NEW"] == [["2026-11-02", None]]
    assert former_members(p, "2013-01-01") == ["BBB", "CCC"]


def test_daily_rows_label_the_next_five_trading_days(data):
    """with every_day each trading day gets a row, labeled from the next open to the open 5 trading days after it"""
    panel, market, cons, daily, _ = data
    d = weekly_frame(daily, cons, every_day=True)
    row = d[d["fwd_ret"].notna()].iloc[123]
    p = panel[panel["Ticker"] == row["Ticker"]].set_index("date").sort_index()
    after = p.index[p.index > row["date"]]
    assert row["fwd_ret"] == pytest.approx(p["open"][after[5]] / p["open"][after[0]] - 1)
    assert row["label_end"] == after[5]


def test_training_only_uses_labels_known_that_night(data):
    """a daily row only trains a model once its sell open has happened"""
    from stock_predictor.ranking import train_rows_known_by

    panel, market, cons, daily, _ = data
    d = weekly_frame(daily, cons, every_day=True)
    night = sorted(d["date"].unique())[300]
    rows = train_rows_known_by(d, night)
    assert (rows["label_end"] <= night).all()
    days = sorted(d["date"].unique())
    # the newest row it can use is the one whose 5 day trade ended right at that night's open
    assert rows["date"].max() == days[days.index(night) - 6]


def test_features_are_ranked_within_each_week(data):
    _, _, _, _, w = data
    week = w[w["date"] == w["date"].unique()[60]]
    assert week["r_21"].between(-0.5, 0.5).all()
    assert week["target"].dropna().between(-0.5, 0.5).all()


def test_training_rows_skip_the_week_before(data):
    """on ranking night the previous week's label isn't known yet (it ends at monday's open)"""
    _, _, _, _, w = data
    dates = sorted(w["date"].unique())
    rows = train_rows_before(w, dates, 80)
    assert rows["date"].max() == dates[78]


def _ranked(n=30):
    return pd.DataFrame({"Ticker": [f"S{i:02d}" for i in range(n)], "score": np.linspace(1, 0, n),
                         "sector": [SECTORS[0] if i < 15 else SECTORS[1 + i % 3] for i in range(n)]})


def test_portfolio_size_and_sector_cap():
    picks = select_portfolio(_ranked(), n=10, sector_cap=4)
    r = _ranked().set_index("Ticker")
    assert len(picks) == 10
    assert (r.loc[picks, "sector"] == SECTORS[0]).sum() == 4


def test_portfolio_keeps_held_stocks_still_near_the_top():
    held = {"S12", "S29"}
    picks = select_portfolio(_ranked(), held=held, n=5, sector_cap=5, keep_rank=15)
    assert "S12" in picks
    assert "S29" not in picks


def test_excluded_stocks_are_never_new_buys():
    picks = select_portfolio(_ranked(), n=5, sector_cap=5, exclude={"S00", "S01"})
    assert "S00" not in picks and "S01" not in picks
    # but a held one isn't dumped just for having earnings
    assert "S00" in select_portfolio(_ranked(), held={"S00"}, n=5, sector_cap=5, exclude={"S00"})


def test_retrain_promotes_without_a_champion_and_compares_fairly(data):
    _, _, _, _, w = data
    first = retrain_and_compare(w, None, kind="ridge", check_weeks=8)
    assert first.promoted
    # the lagged model never trained on the check weeks
    assert pd.Timestamp(first.lagged.train_end) < pd.Timestamp(first.check_weeks[0])
    # a champion trained on the check weeks can't be compared, so the newer one takes over
    second = retrain_and_compare(w, first.live, kind="ridge", check_weeks=8)
    assert second.promoted and second.champion_ic is None
    # the same lagged model against itself doesn't win
    third = retrain_and_compare(w, first.lagged, kind="ridge", check_weeks=8)
    assert third.champion_ic is not None


def test_rank_universe_orders_every_stock(data):
    _, _, cons, daily, w = data
    model = RankerModel(kind="ridge").fit(w)
    ranked = rank_universe(model, latest_cross_section(daily, cons))
    assert list(ranked["rank"]) == list(range(1, len(ranked) + 1))
    assert ranked["score"].is_monotonic_decreasing
    assert all(isinstance(r, list) for r in ranked["reasons"])


def test_blend_scores_are_week_ranks_with_reasons(data):
    """the blend averages two models' ranks within each week, so scores stay between -0.5 and 0.5"""
    _, _, cons, daily, w = data
    model = RankerModel(kind="lgbm_blend").fit(w)
    s = model.score(w)
    assert np.nanmin(s) >= -0.5 and np.nanmax(s) <= 0.5
    ranked = rank_universe(model, latest_cross_section(daily, cons))
    assert len(ranked) == latest_cross_section(daily, cons).shape[0]


def test_backtest_skips_weeks_without_results(data):
    """the newest weeks have no next week return yet, they must not show up as flat weeks"""
    from stock_predictor.ranking import backtest
    _, _, _, _, w = data
    w = w.assign(s=w["r_21"])
    bt = backtest(w, "s", n=3, sector_cap=3)
    assert bt["date"].max() < w["date"].max()
    assert set(bt["date"]) == set(w.loc[w["fwd_ret"].notna(), "date"])


# ---------- backtest money math ----------

def test_dollar_volume_uses_the_price_people_paid(data):
    """a later dividend lowers old adjusted prices, that must not change how big a stock looked back then"""
    panel, market, _, _, _ = data
    p = panel.assign(raw_close=panel["close"])
    adjusted = p.assign(close=p["close"] * 0.5, open=p["open"] * 0.5)
    a, b = daily_features(p, market), daily_features(adjusted, market)
    pd.testing.assert_series_equal(a["dollar_vol_63"], b["dollar_vol_63"])
    # the old way still works and does change
    old = daily_features(adjusted, market, real_dollars=False)
    assert not np.allclose(old["dollar_vol_63"].dropna(), a["dollar_vol_63"].dropna())


def test_a_stock_that_stops_trading_is_sold_at_its_last_price():
    """a held stock that crashes and never trades again has to show the loss, not 0%"""
    from stock_predictor.ranking import backtest

    panel, market, cons = _panel(n_days=300, n_tickers=6)
    rebal = rebalance_dates(panel["date"])
    week = rebal[-10]
    days = pd.DatetimeIndex(sorted(panel["date"].unique()))
    buy, last = days[days.get_loc(week) + 1], days[days.get_loc(week) + 3]
    gone = (panel["Ticker"] == "T00") & (panel["date"] > last)
    panel.loc[(panel["Ticker"] == "T00") & (panel["date"] == buy), "open"] = 100.0
    panel.loc[(panel["Ticker"] == "T00") & (panel["date"] == last), "close"] = 40.0
    w = weekly_frame(daily_features(panel[~gone], market), cons)
    row = w[(w["Ticker"] == "T00") & (w["date"] == week)].iloc[0]
    assert np.isnan(row["fwd_ret"]) and np.isnan(row["target"])
    assert row["held_ret"] == pytest.approx(-0.6)
    # and the backtest uses it, unless it's told to go back to the old way
    only = w[(w["date"] == week)].assign(s=lambda x: (x["Ticker"] == "T00") * 1.0)
    assert backtest(only, "s", n=1, cost_bps=0)["gross"].iloc[0] == pytest.approx(-0.6)
    assert backtest(only, "s", n=1, cost_bps=0, missing_as_flat=True)["gross"].iloc[0] == 0.0
    # every other row is the normal weekly return
    rest = w[w["fwd_ret"].notna()]
    pd.testing.assert_series_equal(rest["held_ret"], rest["fwd_ret"], check_names=False)


def test_the_newest_week_stays_unknown(data):
    """no sell day yet means no made up return"""
    _, _, _, _, w = data
    assert w.loc[w["date"] == w["date"].max(), "held_ret"].isna().all()


def test_sharpe_over_cash():
    from stock_predictor.ranking import perf, weekly_cash

    r = pd.Series([0.02, -0.01, 0.03, 0.0])
    cash = pd.Series([0.001] * 4)
    out = perf(r, cash)
    assert out["sharpe_over_cash"] == pytest.approx((r - 0.001).mean() / r.std() * np.sqrt(52))
    assert out["sharpe_over_cash"] < out["sharpe"]
    assert "sharpe_over_cash" not in perf(r)
    # uses the newest yield known on ranking night
    y = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-12"]), "yield_pct": [5.2, 2.6]})
    c = weekly_cash(y, pd.DatetimeIndex(["2026-01-09", "2026-01-16"]))
    assert c.tolist() == pytest.approx([0.001, 0.0005])


def test_bootstrap_gap():
    from stock_predictor.ranking import bootstrap_gap

    rng = np.random.default_rng(1)
    b = pd.Series(rng.normal(0, 0.02, 200))
    sure = bootstrap_gap(b + 0.002, b, draws=500)
    assert sure["gap_per_year"] == pytest.approx(0.104) and sure["low"] == pytest.approx(0.104)
    noisy = bootstrap_gap(pd.Series(rng.normal(0, 0.02, 200)), b, draws=500)
    assert noisy["low"] < noisy["gap_per_year"] < noisy["high"]


def test_seed_reaches_the_trees():
    """the live recipe stays on seed 42, and another seed really gets used"""
    assert RankerModel()._new().get_params()["random_state"] == 42
    assert RankerModel(seed=7)._new().get_params()["random_state"] == 7
