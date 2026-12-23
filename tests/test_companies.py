import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from stock_predictor import data


# a few made up renames: a chain, a ticker that went to someone else, and one that came back
CHANGES = pd.DataFrame([("AAA", "BBB", "2019-12-05"), ("BBB", "CCC", "2022-02-17"), ("IR", "TT", "2020-03-03"),
                        ("FISV", "FI", "2023-06-07"), ("FI", "FISV", "2025-11-11")], columns=["old", "new", "date"])


# renames in a row all lead to the ticker the company has today
def test_rename_chain_ends_at_todays_ticker():
    assert data.follow_ticker_changes("AAA", "2001-01-02", "2019-12-05", CHANGES) == [("CCC", "2001-01-02", "2019-12-05")]
    assert data.follow_ticker_changes("BBB", "2019-12-05", "2022-02-17", CHANGES) == [("CCC", "2019-12-05", "2022-02-17")]


# a company that left the index and got renamed years later still leads to its new ticker
def test_rename_after_leaving_the_index():
    assert data.follow_ticker_changes("AAA", "2001-01-02", "2015-01-05", CHANGES) == [("CCC", "2001-01-02", "2015-01-05")]


# when a new company takes over the old ticker, the time before the change goes with the company that left it
def test_reused_ticker_gets_split_at_the_change():
    assert data.follow_ticker_changes("IR", "2010-11-17", None, CHANGES) == [
        ("TT", "2010-11-17", "2020-03-03"), ("IR", "2020-03-03", None)]
    # and a stretch that only starts after the change belongs to the new company
    assert data.follow_ticker_changes("IR", "2020-03-03", None, CHANGES) == [("IR", "2020-03-03", None)]


# a ticker that changed and later changed back
def test_ticker_that_came_back():
    assert data.follow_ticker_changes("FISV", "2001-04-02", "2023-06-07", CHANGES) == [("FISV", "2001-04-02", "2023-06-07")]
    assert data.follow_ticker_changes("FI", "2023-06-07", "2025-11-11", CHANGES) == [("FISV", "2023-06-07", "2025-11-11")]


# the real files: facebook counts from 2013, and the old by-ticker way is still there to compare with
def test_meta_keeps_its_facebook_years():
    current = [{"symbol": s, "date_added": None} for s in ("META", "SKYD", "TFC", "FISV", "IR", "TT")]
    joined = data.membership_periods(current)
    assert joined["META"] == [["2013-12-23", None]]
    assert joined["FISV"] == [["2001-04-02", None]]
    assert joined["SKYD"][-1][1] is None and joined["SKYD"][0][0] < "2000"
    assert "BBT" not in joined and "PARA" not in joined and "FB" not in joined
    assert joined["IR"] == [["2020-03-03", None]]
    assert data.membership_periods(current, follow_renames=False)["META"] == [["2022-06-09", None]]


# every rename needs a company id and a place to check it, and no symbol can lead back to itself on the same day
def test_ticker_change_file_is_complete():
    ch = data.load_ticker_changes()
    assert ch[["old", "new", "date", "company", "cik", "source"]].notna().all().all()
    assert ch["source"].str.startswith("https://").all()
    assert not ch.duplicated(["old", "date"]).any()
    assert (ch["old"] != ch["new"]).all()


# suffixes and generic words don't make two companies the same
def test_company_names():
    assert data.same_company("Fiserv, Inc.", "Fiserv")
    assert data.same_company("The Goodyear Tire & Rubber Company", "Goodyear Tire & Rubber")
    assert not data.same_company("Beacon Financial Corporation", "BB&T Corporation")
    assert not data.same_company("Parabolic Technologies, Inc.", "Paramount Global")
    assert not data.same_company("Beam Therapeutics Inc.", "Bank of America Corp")


# the check is about any reused symbol, not a list of known ones
def test_a_reused_symbol_is_caught_by_name():
    companies = pd.DataFrame([("OLD", "Acme Rockets", "1", "2013-01-01", "2016-01-01", "9"),
                              ("OLD", "Zebra Mining", "2", "2018-01-01", "2019-01-01", "9"),
                              ("WAS", "Fizz Drinks", "3", "2013-01-01", "2014-01-01", "9")],
                             columns=["ticker", "names", "cik", "first_seen", "last_seen", "wiki_revision"])
    changes = pd.DataFrame([("WAS", "NOW", "2014-01-01", "Fizz Drinks, now Pop Drinks")], columns=["old", "new", "date", "company"])
    reviewed = pd.DataFrame([("NEWNAME", "Totally Rebranded Inc.", "yes")], columns=["symbol", "yahoo_name", "same"])
    periods = {"OLD": [["2010-01-01", "2016-01-15"]], "NOW": [["2010-01-01", "2015-01-01"]],
               "NEWNAME": [["2010-01-01", "2015-01-01"]], "NONAME": [["2010-01-01", "2015-01-01"]]}

    def check(**names):
        return set(data.wrong_companies(names, periods, "2013-01-01", companies, changes, reviewed))

    assert check(OLD="Acme Rockets Inc.") == set()
    # someone else has the symbol today, or held it at a different time
    assert check(OLD="Bright Software Corp.") == {"OLD"}
    assert check(OLD="Zebra Mining Co.") == {"OLD"}
    # the name from before a confirmed rename counts, and so does one checked by hand
    assert check(NOW="Pop Drinks Inc.", NEWNAME="Totally Rebranded Inc.") == set()
    # nobody can vouch for a symbol without a name
    assert check(OLD=None, NONAME="Whoever Corp") == {"OLD", "NONAME"}


# the two that were found in the data
def test_bbt_and_para_would_be_caught():
    periods = data.membership_periods([], follow_renames=False)
    bad = data.wrong_companies({"BBT": "Beacon Financial Corporation", "PARA": "Parabolic Technologies, Inc.",
                                "GME": "GameStop Corporation"}, periods, "2013-01-01")
    assert set(bad) == {"BBT", "PARA"}


# prices alone can give away a wrong company: hardly any trading, or an impossible price
def test_prices_no_index_member_would_have():
    days = pd.bdate_range("2015-01-01", periods=30)
    rows = [(t, d, c, v) for t, c, v in (("BIG", 50.0, 2e6), ("TINY", 20.0, 1e5), ("SPLITS", 8e7, 1e5)) for d in days]
    panel = pd.DataFrame(rows, columns=["Ticker", "date", "close", "volume"])
    periods = {t: [["2014-01-01", "2016-01-01"]] for t in ("BIG", "TINY", "SPLITS")}
    assert set(data.implausible_prices(panel, periods, ["BIG", "TINY", "SPLITS"])) == {"TINY", "SPLITS"}
    # what it traded like after leaving doesn't matter
    panel.loc[(panel["Ticker"] == "BIG") & (panel["date"] > "2015-01-20"), "volume"] = 10
    periods["BIG"] = [["2014-01-01", "2015-01-20"]]
    assert data.implausible_prices(panel, periods, ["BIG"]) == {}
    # prices that only start after it left can't be from its time in the index
    periods["BIG"] = [["2013-01-01", "2014-06-01"]]
    assert set(data.implausible_prices(panel, periods, ["BIG"])) == {"BIG"}


# a ticker whose company id changed between two index lists has to be a confirmed rename or looked at by hand
def test_every_company_id_change_was_looked_at():
    companies = pd.read_csv(data.COMPANIES_CSV, dtype=str)
    ids = companies.dropna(subset=["cik"]).groupby("ticker")["cik"].nunique()
    changed = set(ids[ids > 1].index)
    reviewed = set(pd.read_csv(data.REVIEWED_CSV, dtype=str)["symbol"])
    renamed = set(data.load_ticker_changes()["old"])
    assert changed <= reviewed | renamed, sorted(changed - reviewed - renamed)


# dividends never touch the real close, and the adjusted prices match what yahoo's own adjusting gives
def test_raw_close_is_kept_next_to_adjusted_prices():
    sub = pd.DataFrame({"Open": [10.0], "High": [12.0], "Low": [9.0], "Close": [11.0], "Adj Close": [5.5], "Volume": [100]})
    out = data._adjusted(sub)
    assert out.loc[0, ["Open", "High", "Low", "Close", "raw_close"]].tolist() == [5.0, 6.0, 4.5, 5.5, 11.0]


# one changed number in a frozen file has to be noticed
def test_snapshot_notices_a_changed_file(tmp_path):
    from freeze_snapshot import changed_files, describe

    f = tmp_path / "spy.csv"
    f.write_text("date,open\n2026-01-02,1.0\n2026-01-05,2.0\n")
    manifest = {"files": {"spy.csv": describe(f)}}
    assert manifest["files"]["spy.csv"]["rows"] == 2
    assert changed_files(tmp_path, manifest) == []
    f.write_text("date,open\n2026-01-02,1.0\n2026-01-05,2.1\n")
    assert changed_files(tmp_path, manifest) == ["spy.csv"]


# a company yahoo deleted after a buyout keeps the prices from an earlier download, everything else stays fresh
def test_vanished_companies_keep_their_earlier_prices():
    from download_data import fill_vanished

    def panel(ticker, price):
        return pd.DataFrame({"date": pd.to_datetime(["2026-12-03", "2026-12-04"]), "Ticker": ticker, "close": price})

    fresh = panel("AAA", 2.0).assign(raw_close=3.0)
    out, filled = fill_vanished(fresh, pd.concat([panel("AAA", 1.0), panel("GONE", 7.0), panel("OTHER", 9.0)]), ["AAA", "GONE"], "2026-12-04")
    assert filled == ["GONE"]
    assert out[out["Ticker"] == "AAA"]["close"].tolist() == [2.0, 2.0]
    assert out[out["Ticker"] == "GONE"][["close", "raw_close"]].values.tolist() == [[7.0, 7.0]]
