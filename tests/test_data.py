import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from stock_predictor import data


# a tiny index history: AAPL and BRK.B still in, OLD left, last update 2026-08-18
def _history(tmp_path: Path) -> Path:
    path = tmp_path / "sp500_history.csv"
    path.write_text("ticker,start_date,end_date\nAAPL,1996-01-02,\nBRK.B,2010-02-16,\nOLD,1996-01-02,2026-08-18\n")
    return path


# a fake wikipedia page with one good row, one new joiner, one unknown symbol and one junk cell
def _page() -> str:
    rows = [
        ("AAPL", "Apple", "Information Technology", "1982-11-30"),
        ("BRK.B", "Berkshire Hathaway", "Financials", "2010-02-16"),
        ("NEWCO", "New Co", "Industrials", "2026-10-01"),
        ("FAKE", "Planted", "Energy", "2001-01-01"),
        ("BAD;SYM", "Junk", "Energy", "2026-11-01"),
    ]
    cells = "".join(f"<tr><td>{s}</td><td>{n}</td><td>{g}</td><td>{d}</td></tr>" for s, n, g, d in rows)
    return ("<table><tr><th>Symbol</th><th>Security</th><th>GICS Sector</th><th>Date added</th></tr>"
            f"{cells}</table>")


class _Reply:
    text = _page()

    def raise_for_status(self):
        pass


# junk symbols and ones the history has never seen get dropped, new joiners after the last update stay
def test_constituents_only_keep_symbols_the_history_backs_up(tmp_path):
    with patch.object(data, "HISTORY_CSV", _history(tmp_path)), patch.object(data.requests, "get", return_value=_Reply()):
        out = data.get_sp500_constituents()
    assert [c["symbol"] for c in out] == ["AAPL", "BRK-B", "NEWCO"]
    assert out[0]["sector"] == "Information Technology"


# without the history file only the symbol check applies
def test_constituents_without_history_still_check_symbols(tmp_path):
    with patch.object(data, "HISTORY_CSV", tmp_path / "missing.csv"), patch.object(data.requests, "get", return_value=_Reply()):
        out = data.get_sp500_constituents()
    assert [c["symbol"] for c in out] == ["AAPL", "BRK-B", "FAKE", "NEWCO"]


# the symbol check matches the api's: plain yahoo symbols pass, anything else doesn't
def test_ticker_pattern():
    for good in ("AAPL", "BRK-B", "BF.B", "^GSPC", "EURUSD=X"):
        assert data.TICKER_RE.fullmatch(good)
    for bad in ("", "aapl", "<script>", "AAPL;rm", "A" * 11, "../x"):
        assert not data.TICKER_RE.fullmatch(bad)
