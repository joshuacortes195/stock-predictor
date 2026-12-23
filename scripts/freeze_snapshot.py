"""freezes the downloaded data into a dated folder, so every rerun reads the exact same numbers

run scripts/download_data.py first. copies the prices and company list into data/snapshots/<name>/, adds the market,
spy and treasury numbers next to them, and writes data/snapshots/<name>.json with the row count and sha256 of each
file. only that small json goes in git, the folder itself is too big. --check compares a folder against its json.

Usage:
    python scripts/freeze_snapshot.py --name 2026-12-04
    python scripts/freeze_snapshot.py --name 2026-12-04 --check
"""

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import pandas as pd

from stock_predictor.data import fetch_benchmarks, fetch_market_context, load_panel

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOTS = ROOT / "data" / "snapshots"
FILES = ("sp500_panel.csv", "constituents.json", "market.csv", "spy.csv", "cash.csv")


# fingerprint and size of one file
def describe(path: Path) -> dict:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    rows = len(json.loads(path.read_text())) if path.suffix == ".json" else sum(1 for _ in path.open()) - 1
    return {"sha256": digest.hexdigest(), "rows": rows, "bytes": path.stat().st_size}


# names of the files that don't match what was written down when the snapshot was made
def changed_files(folder: Path, manifest: dict) -> list[str]:
    return [f for f, want in manifest["files"].items()
            if not (folder / f).exists() or describe(folder / f)["sha256"] != want["sha256"]]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="usually the last price date")
    ap.add_argument("--source", default=str(ROOT / "data" / "raw"))
    ap.add_argument("--check", action="store_true", help="only check an existing snapshot")
    args = ap.parse_args()
    folder, manifest_path = SNAPSHOTS / args.name, SNAPSHOTS / f"{args.name}.json"

    if args.check:
        bad = changed_files(folder, json.loads(manifest_path.read_text()))
        print("snapshot matches" if not bad else f"these files changed: {', '.join(bad)}")
        sys.exit(1 if bad else 0)

    # a snapshot never gets overwritten, that's the whole point of it
    if manifest_path.exists():
        sys.exit(f"{manifest_path} already exists, pick another name")
    folder.mkdir(parents=True, exist_ok=True)
    source = Path(args.source)
    for f in ("sp500_panel.csv", "constituents.json"):
        shutil.copyfile(source / f, folder / f)
    panel = load_panel(str(folder / "sp500_panel.csv"))
    start, end = str(panel["date"].min().date()), str((panel["date"].max() + pd.Timedelta(days=1)).date())

    # already saved context gets reused, otherwise it comes from yahoo now
    if all((source / f).exists() for f in FILES[2:]):
        for f in FILES[2:]:
            shutil.copyfile(source / f, folder / f)
    else:
        spy, cash = fetch_benchmarks(start, end)
        for f, df in zip(FILES[2:], (fetch_market_context(start=start, end=end), spy, cash)):
            df.to_csv(folder / f, index=False)

    manifest = {"name": args.name, "first_day": start, "last_day": str(panel["date"].max().date()),
                "tickers": int(panel["Ticker"].nunique()), "files": {f: describe(folder / f) for f in FILES}}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
