"""weekly retrain: trains a challenger on fresh data and checks it against the live model fairly

run scripts/download_data.py first so the data runs up to today.

Usage:
    python scripts/retrain_weekly.py --champion path/to/ranker_lagged.joblib --out out_dir
    (leave out --champion when there's no live model yet)

writes to out_dir: ranker.joblib (the model to trade with), ranker_lagged.joblib (its twin for next
week's check) and result.json (promoted or not, and why).
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import joblib

from stock_predictor.ranking import retrain_and_compare
from train_ranker import ROOT, load_weekly


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--champion", help="the live model's lagged twin")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    # same model family the full backtest picked
    metrics = json.loads((ROOT / "models" / "ranker_metrics.json").read_text())
    kind = metrics["selected_model"]
    # trains on a row per trading day when the backtest did, so it matches what was tested
    every_day = metrics.get("training_rows") == "daily"
    champion = joblib.load(args.champion) if args.champion and Path(args.champion).exists() else None

    w, _, d = load_weekly(every_day=every_day)
    rr = retrain_and_compare(w, champion, kind=kind, train_on=d)
    joblib.dump(rr.live, out / "ranker.joblib")
    joblib.dump(rr.lagged, out / "ranker_lagged.joblib")
    result = {
        "kind": kind,
        "promoted": rr.promoted,
        "reason": rr.reason,
        "challenger_ic": rr.challenger_ic,
        "champion_ic": rr.champion_ic,
        "check_weeks": rr.check_weeks,
        "train_start": rr.live.train_start,
        "train_end": rr.live.train_end,
        "train_rows": rr.live.n_train_rows,
    }
    (out / "result.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
