"""monthly refresh of the ranker the app serves, run by .github/workflows/refresh-models.yml

run scripts/download_data.py first. trains a challenger on data up to today and only swaps it into
models/ when it beats the current model on the last 13 weeks, the same rule the paper bot's weekly
retrain uses. writes a one line summary to data/refresh_note.txt for the commit message.

Usage:
    python scripts/refresh_models.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import joblib

from stock_predictor.ranking import retrain_and_compare
from train_ranker import ROOT, load_weekly

MODELS = ROOT / "models"


def main() -> None:
    metrics_path = MODELS / "ranker_metrics.json"
    metrics = json.loads(metrics_path.read_text())
    champion = joblib.load(MODELS / "ranker_lagged.joblib")

    w, _, d = load_weekly(every_day=metrics.get("training_rows") == "daily")
    rr = retrain_and_compare(w, champion, kind=metrics["selected_model"], train_on=d)

    # only a better model replaces the one in the repo
    if rr.promoted:
        joblib.dump(rr.live, MODELS / "ranker.joblib")
        joblib.dump(rr.lagged, MODELS / "ranker_lagged.joblib")
        metrics["live_model"] = {"train_start": rr.live.train_start, "train_end": rr.live.train_end,
                                 "rows": rr.live.n_train_rows}
        metrics["lagged_check"] = {"weeks": rr.check_weeks, "ic": rr.challenger_ic}
        metrics_path.write_text(json.dumps(metrics, indent=2))

    note = ("ranker updated" if rr.promoted else "ranker kept") + f" ({rr.reason})"
    (ROOT / "data" / "refresh_note.txt").write_text(note)
    print(note)


if __name__ == "__main__":
    main()
