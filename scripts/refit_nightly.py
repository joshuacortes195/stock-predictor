"""nightly refit: the live ranker relearns from everything known up to tonight, so it's never behind

run scripts/download_data.py first. the model learns from finished weeks (a ranking night's result is
known at the open a week later), so on the night a new result comes in the model gets refit on it with
the same recipe, days before the saturday check would have. nights with nothing new are skipped.
before a refit is used, its ranking of tonight's stocks gets compared with the current model's: a broken
data night would scramble the ranking, so a refit that barely agrees with the current model is thrown away.
the weekly retrain still runs the full promotion check.

Usage:
    python scripts/refit_nightly.py --current path/to/ranker.joblib --out out_dir

writes to out_dir: ranker.joblib (when there was something new and the refit passes) and result.json.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import joblib
import pandas as pd

from stock_predictor.ranking import RankerModel, train_rows_known_by
from train_ranker import ROOT, load_weekly

# the refit's ranking of tonight's stocks has to line up at least this well with the current model's
MIN_AGREEMENT = 0.5


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--current", help="the model trading right now")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    metrics = json.loads((ROOT / "models" / "ranker_metrics.json").read_text())
    current = joblib.load(args.current) if args.current and Path(args.current).exists() else None
    kind = current.kind if current else metrics["selected_model"]
    every_day = metrics.get("training_rows") == "daily"

    w, _, d = load_weekly(every_day=every_day)
    t = d if d is not None else w
    rows = train_rows_known_by(t, pd.Timestamp.max)
    # nothing finished since the current model was trained, so there's nothing new to learn tonight
    if current is not None and current.n_train_rows == len(rows) and current.train_end == str(rows["date"].max().date()):
        result = {"kind": kind, "refit": False, "new": False, "reason": "no new results since the last refit"}
        (out / "result.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))
        return
    model = RankerModel(kind=kind).fit(rows)

    # tonight's stocks, ranked by both models
    tonight = t[t["date"] == t["date"].max()]
    agreement = None
    if current is not None:
        agreement = float(pd.Series(model.score(tonight)).corr(pd.Series(current.score(tonight)), method="spearman"))
    ok = agreement is None or agreement >= MIN_AGREEMENT
    if ok:
        joblib.dump(model, out / "ranker.joblib")

    result = {
        "kind": kind,
        "refit": ok,
        "new": True,
        "reason": (f"nightly refit, agrees {agreement:.2f} with the current model" if agreement is not None else "nightly refit")
        if ok else f"refit agrees only {agreement:.2f} with the current model, kept the current one",
        "agreement": agreement,
        "train_start": model.train_start,
        # the newest day whose prices it learned from (the sell open of the newest known result)
        "train_end": str(rows["label_end"].max().date()),
        "train_rows": model.n_train_rows,
    }
    (out / "result.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
