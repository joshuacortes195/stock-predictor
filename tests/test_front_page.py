"""the saved top 20 and the backtest next to it: real shape, honest numbers, never borrowed by another model"""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]

import save_front_page
from api import app as api_app
from stock_predictor import front_page
from stock_predictor.plain_reasons import plain_reason
from stock_predictor.ranking import FEATURE_LABELS, FEATURES, STOCK_FEATURES, RankerModel

RESULTS = json.loads((ROOT / "data" / "snapshots" / "2026-12-04.results.json").read_text())


# the page's numbers are the seed averages in the results file, not the old single run
def test_summary_matches_the_results_file():
    s = front_page.backtest_summary(RankerModel(kind="lgbm_blend"))
    assert s["tested_on"] == "2026-12-04" and s["runs"] == 10
    old, recent = s["periods"]
    assert round(recent["annual_return"]["mean"], 3) == 0.298 and round(recent["spy_annual_return"], 3) == 0.179
    assert round(old["annual_return"]["mean"], 3) == 0.143 and round(old["spy_annual_return"], 3) == 0.112
    # the weak spots the page points at
    assert all(p["gap_to_spy"]["low"] < 0 < p["gap_to_spy"]["high"] for p in s["periods"])
    assert recent["runs_behind_spy"]["2024"] == 9
    assert old["sharpe_over_cash"] < old["spy_sharpe_over_cash"]


# a model built another way gets no numbers instead of someone else's
@pytest.mark.parametrize("model", [RankerModel(kind="ridge"), RankerModel(features=FEATURES[:-1])])
def test_another_recipe_gets_no_backtest(model):
    assert front_page.backtest_summary(model) is None
    assert front_page.model_info(model)["backtest"] is None


# the note about old prices goes away once the model learned from the repaired ones
def test_the_price_repair_note_follows_the_model():
    assert front_page.model_info(RankerModel(train_end="2026-11-20"))["before_price_repair"]
    assert not front_page.model_info(RankerModel(train_end="2026-12-18"))["before_price_repair"]


# every per stock feature has plain words for both directions, so no short form ever reaches the page
def test_reasons_are_in_plain_words():
    for f in STOCK_FEATURES:
        low, high = (plain_reason(f"{FEATURE_LABELS[f]} ({x} vs peers)") for x in ("low", "high"))
        assert "vs peers" not in low + high and low != high
    assert plain_reason("last week's return (low vs peers)") == "did worse than most stocks this past week"
    assert plain_reason("Energy sector") == "it's in the Energy sector"
    page = json.loads((ROOT / "models" / "front_page.json").read_text())
    assert not any("vs peers" in r for s in page["top"] for r in s["reasons"])


# a newer refit of the same recipe keeps the test, with its own training date
def test_a_monthly_refit_keeps_the_recipes_test():
    info = front_page.model_info(RankerModel(train_end="2027-01-22"))
    assert info["trained_through"] == "2027-01-22" and info["backtest"]["tested_on"] == "2026-12-04"


# results saved before the inputs were written down can't be matched to a model, so they're skipped
def test_results_without_inputs_are_skipped(tmp_path):
    (tmp_path / "x.results.json").write_text(json.dumps({k: v for k, v in RESULTS.items() if k != "features"}))
    assert front_page.backtest_summary(RankerModel(), tmp_path) is None


# today's prices only count after the close
@pytest.mark.parametrize("now,day", [
    ("2026-12-23 11:00", "2026-12-22"), ("2026-12-23 16:29", "2026-12-22"), ("2026-12-23 16:30", "2026-12-23"),
])
def test_last_closed_day(now, day):
    assert front_page.last_closed_day(pd.Timestamp(now, tz="America/New_York")) == pd.Timestamp(day)


# a stand-in ranker that likes whatever went up the most lately
class FakeRanker:
    def score(self, df):
        return df["r_5"].to_numpy()

    def reasons(self, df):
        return [["1-month return (high vs peers)"]] * len(df)


# an unfinished trading day never makes it into the ranking
def test_build_ranking_leaves_out_an_unfinished_day(monkeypatch):
    days = pd.bdate_range(end="2026-12-23", periods=300)
    rng = np.random.default_rng(1)
    names = [f"S{i}" for i in range(30)]
    panel = pd.concat([pd.DataFrame({"date": days, "Ticker": t, "close": 100 * np.cumprod(1 + rng.normal(0, 0.01, 300)),
                                     "volume": 1000}) for t in names])
    panel["open"] = panel["raw_close"] = panel["close"]
    monkeypatch.setattr(front_page, "get_sp500_constituents", lambda: [{"symbol": t, "name": t + " Inc", "sector": "Energy"} for t in names])
    monkeypatch.setattr(front_page, "fetch_recent_panel", lambda *a, **k: panel)
    monkeypatch.setattr(front_page, "fetch_market_context", lambda **k: pd.DataFrame({"date": days, "mkt_close": 4000.0, "vix_close": 20.0}))
    noon, night = (pd.Timestamp(f"2026-12-23 {h}:00", tz="America/New_York") for h in (12, 20))
    assert front_page.build_ranking(FakeRanker(), now=noon)["as_of_date"] == "2026-12-22"
    r = front_page.build_ranking(FakeRanker(), now=night)
    assert r["as_of_date"] == "2026-12-23" and r["total"] == 30
    assert [x["rank"] for x in r["rows"]] == list(range(1, 31)) and r["rows"][0]["name"].endswith(" Inc")


# bad downloads stop the save, so the page keeps its last good list
def test_save_refuses_thin_or_old_rankings():
    today = pd.Timestamp("2026-12-23")
    assert save_front_page.problem({"total": 501, "as_of_date": "2026-12-23"}, today) is None
    assert "30 stocks" in save_front_page.problem({"total": 30, "as_of_date": "2026-12-23"}, today)
    assert "2026-12-01" in save_front_page.problem({"total": 501, "as_of_date": "2026-12-01"}, today)


# the committed list is a real one: 20 stocks in order, next to the same test results the api sends
def test_saved_list_is_whole_and_up_to_date_with_the_results():
    page = json.loads((ROOT / "models" / "front_page.json").read_text())
    assert [s["rank"] for s in page["top"]] == list(range(1, 21)) and page["total"] >= save_front_page.MIN_STOCKS
    assert page["as_of_date"] <= page["made_on"]
    # the entrance draws exactly the stocks that got ranked, a to z so nothing hints at a rank
    assert page["symbols"] == sorted(set(page["symbols"])) and len(page["symbols"]) == page["total"]
    assert {s["ticker"] for s in page["top"]} <= set(page["symbols"])
    assert page["model"]["backtest"] == api_app.RANKER_INFO["backtest"]


# the api sends the same model info as the saved list, so the page can swap one for the other
def test_rank_endpoint_sends_the_honest_backtest(monkeypatch):
    rows = [{"ticker": f"S{i}", "name": "x", "rank": i, "percentile": 1.0, "sector": "Energy", "reasons": []} for i in range(1, 31)]
    ranking = {"as_of_date": "2026-12-23", "total": 30, "rows": rows}
    monkeypatch.setattr(api_app, "_ranking", lambda: ranking)
    api_app._request_log.clear()
    client = api_app.app.test_client()
    top = client.get("/api/rank").get_json()
    assert len(top["top"]) == 20 and top["model"] == api_app.RANKER_INFO
    one = client.get("/api/rank?ticker=S25").get_json()
    assert one["rank"] == 25 and "holdout" not in one["model"]


# the image leaves data/ out except the results file, and both builds get the files they read
def test_docker_image_gets_the_files_the_page_needs():
    ignore = (ROOT / ".dockerignore").read_text().splitlines()
    assert ignore.index("!data/snapshots/*.results.json") > ignore.index("data/")
    docker = (ROOT / "Dockerfile").read_text()
    assert re.search(r"^COPY data/snapshots/ data/snapshots/$", docker, re.M)
    assert re.search(r"^COPY models/front_page.json /models/front_page.json$", docker, re.M)
