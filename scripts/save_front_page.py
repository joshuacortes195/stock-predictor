"""saves this week's top 20 to models/front_page.json, the list the app shows before the server has answered

uses the ranker in models/ and prices up to the last close. runs every saturday
(.github/workflows/save-top-20.yml) and after the monthly refresh. it stops without saving when the prices
look wrong, so the page keeps the last good list and shows its date.

Usage:
    python scripts/save_front_page.py
"""

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import joblib
import pandas as pd

from stock_predictor.front_page import TOP_N, build_ranking, last_closed_day, model_info

OUT = ROOT / "models" / "front_page.json"
# fewer stocks than this means the s&p 500 list or most of the prices didn't load
MIN_STOCKS = 450
# the longest normal gap between closes is a holiday weekend
MAX_DAYS_OLD = 5


# yahoo often fails the first time, so each download gets three tries
def fetch(get, tries: int = 3):
    for i in range(tries):
        try:
            return get()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(10 * (i + 1))


# says what's wrong with a ranking, or nothing when it's fine to show
def problem(ranking: dict, today: pd.Timestamp) -> str | None:
    if ranking["total"] < MIN_STOCKS:
        return f"only {ranking['total']} stocks got ranked"
    if (today - pd.Timestamp(ranking["as_of_date"])).days > MAX_DAYS_OLD:
        return f"the newest prices are from {ranking['as_of_date']}"
    return None


def main() -> None:
    ranker = joblib.load(ROOT / "models" / "ranker.joblib")
    ranking = build_ranking(ranker, fetch)
    wrong = problem(ranking, last_closed_day())
    if wrong:
        sys.exit(f"not saved, {wrong}")

    # same shape as /api/rank, plus the day it was made
    page = {
        "made_on": pd.Timestamp.now(tz="America/New_York").strftime("%Y-%m-%d"),
        "as_of_date": ranking["as_of_date"], "total": ranking["total"],
        "model": model_info(ranker), "top": ranking["rows"][:TOP_N],
        # every ranked symbol from a to z, the entrance draws them. the order says nothing about their rank
        "symbols": sorted(r["ticker"] for r in ranking["rows"]),
    }
    OUT.write_text(json.dumps(page, indent=2) + "\n")
    print(f"saved the top {TOP_N} of {page['total']} from prices through {page['as_of_date']}")


if __name__ == "__main__":
    main()
