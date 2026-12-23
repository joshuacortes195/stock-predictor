"""measures the current recipe on a frozen snapshot with several random seeds

the trees sample rows and columns at random, so one run is one draw. this runs the same walk forward test once per
seed and reports the average and the range, never the best one. nothing gets tuned or picked here, and nothing in
models/ is touched.

Usage:
    python scripts/measure_ranker.py --data data/snapshots/2026-12-04 --seeds 0,1,2,3,4 --out some_folder
"""

import argparse
import json
from pathlib import Path

import pandas as pd

from train_ranker import HOLDOUT_START, ROOT, SELECTION_START, load_tables
from stock_predictor.ranking import FEATURES, backtest, bootstrap_gap, summarize_backtest, walk_forward_scores

PERIODS = {"2018 to 2023": (SELECTION_START, HOLDOUT_START), "2024 on": (HOLDOUT_START, "2100-01-01")}
# what gets averaged over the seeds
NUMBERS = {
    "annual_return": lambda r: r["portfolio"]["annual_return"], "sharpe": lambda r: r["portfolio"]["sharpe"],
    "sharpe_over_cash": lambda r: r["portfolio"]["sharpe_over_cash"], "max_drawdown": lambda r: r["portfolio"]["max_drawdown"],
    "volatility": lambda r: r["portfolio"]["annual_volatility"], "ic": lambda r: r["ic_mean"], "ic_t": lambda r: r["ic_tstat"],
    "turnover": lambda r: r["avg_turnover"],
}


# mean, lowest and highest over the seeds, plus the benchmarks and how sure the gap to them is
def summarize_seeds(runs: dict[int, pd.DataFrame]) -> dict:
    results = [summarize_backtest(bt) for bt in runs.values()]
    out = {}
    for name, get in NUMBERS.items():
        v = pd.Series([get(r) for r in results])
        out[name] = {"mean": float(v.mean()), "low": float(v.min()), "high": float(v.max())}
    out["spy"], out["equal_weight"] = results[0]["spy"], results[0]["equal_weight_universe"]
    out["weeks"], out["dates"] = results[0]["weeks"], results[0]["date_range"]
    # splitting the money evenly over every seed's 20 stocks, so the interval isn't about one lucky seed
    table = pd.concat({s: bt.set_index("date")["portfolio"] for s, bt in runs.items()}, axis=1)
    bench = next(iter(runs.values())).set_index("date")
    for b in ("spy", "equal_weight"):
        out[f"gap_to_{b}"] = bootstrap_gap(table.mean(axis=1), bench[b])
        out[f"gap_to_{b}_by_seed"] = {str(s): bootstrap_gap(table[s], bench[b]) for s in table}
    # how many of the runs ended each year behind spy, an average can hide a year where nearly all of them lost
    year = lambda s: (1 + s).groupby(s.index.year).prod()
    behind = table.apply(year).lt(year(bench["spy"]), axis=0).sum(axis=1)
    out["runs_behind_spy"] = {str(y): int(n) for y, n in behind.items()}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--seeds", default="0,1,2,3,4")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    kind = json.loads((ROOT / "models" / "ranker_metrics.json").read_text())["selected_model"]

    t = load_tables(folder=Path(args.data))
    w = t["weekly"]
    runs: dict[str, dict[int, pd.DataFrame]] = {p: {} for p in PERIODS}
    for seed in (int(s) for s in args.seeds.split(",")):
        w["_s"] = walk_forward_scores(w, kind, SELECTION_START, seed=seed)
        for name, (lo, hi) in PERIODS.items():
            part = w[(w["date"] >= pd.Timestamp(lo)) & (w["date"] < pd.Timestamp(hi))]
            runs[name][seed] = backtest(part, "_s", spy=t["spy"], cash=t["cash"])
        # every seed's weekly returns are kept, good or bad
        pd.concat(runs[p][seed].assign(period=p) for p in PERIODS).to_csv(out / f"weekly_seed_{seed}.csv", index=False)
        print(seed, {p: round(summarize_backtest(runs[p][seed])["portfolio"]["annual_return"], 4) for p in PERIODS}, flush=True)

    # the inputs are saved too, so the app can tell if the model it runs is still the recipe that got tested
    result = {"model": kind, "features": FEATURES, "seeds": args.seeds, "data": Path(args.data).name,
              "results": {p: summarize_seeds(r) for p, r in runs.items()}}
    (out / "seeds.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result["results"], indent=2))


if __name__ == "__main__":
    main()
