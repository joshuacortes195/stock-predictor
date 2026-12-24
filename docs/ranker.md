# The weekly ranker (v2): method and results

The long version. The short one is in the [README](../README.md).

## Why v1 wasn't enough

v1 asked "will this one stock go up?" and the honest answer was no better than a coin flip (1 week model: 53.1% accuracy vs a 53.4% baseline, ROC-AUC 0.521). It was also frozen: the download script had a hard coded end date of 2026-06-30, so even a retrain would have learned from the same old window.

v2 changes the question to "which stocks will do better than the others next week?" That's the question a portfolio actually needs answered, and it's one where small, real signals add up across 500 stocks.

## How it works

```
yfinance -> daily prices for today's S&P 500 plus the stocks that left it since 2013, up to today
         -> 27 features per stock per week, ranked against the other stocks that week
         -> label: the stock's open-to-open return from Monday to the next Monday, ranked
         -> LightGBM blend (one model on raw return, one on volatility-adjusted return, ranks averaged)
         -> walk-forward backtest with trading costs, against simple baselines, SPY and an equal-weight S&P
```

- **Timing matches the real trades.** The ranking is made from Friday's close, the bot buys at Monday's open and sells at the next Monday's open. The label is exactly that return, so the backtest can't quietly use the weekend's news.
- **Features** (`src/stock_predictor/ranking.py`): returns over 1 week to 12 months, 12-1 and 6-1 momentum, volatility and downside volatility, biggest daily jump, distance from the 52 week high and low, price vs the 50 and 200 day averages, RSI, volume vs normal, dollar volume, market beta, stock-specific volatility, return vs its own sector, the sector itself, and four market mood inputs (S&P 1 month return and volatility, VIX level and change). Stock features become ranks within each week, so a calm year and a wild year look alike to the model.
- **No looking ahead.** Tests check that changing every price after a date doesn't change any feature on that date, that the label is the exact Monday-to-Monday return, and that a model never trains on the week right before the one it predicts (its label isn't known yet on ranking night).
- **Point-in-time membership.** A stock is only in the universe while it was actually in the S&P 500. The history of who was in when comes from [fja05680/sp500](https://github.com/fja05680/sp500) (MIT), saved as `data/sp500_history.csv`, plus Wikipedia's current list for anything added since that file's last update. So stocks that got added because they already soared can't sneak into earlier years, and stocks that later got dropped are still there for the years they were in.
- **Renames.** Membership goes by company, not by ticker. `data/ticker_changes.csv` lists 46 ticker changes with the date, the SEC company id and a source, so Meta counts from 2013 and not from the day it stopped being FB. Chains work (CBS, VIAC, PARA, PSKY, SKYD), and so does a ticker that went to someone else (IR was Ingersoll-Rand, now Trane, until Gardner Denver took it in 2020).
- **Wrong companies.** A dead ticker often gets reused. Every former member's Yahoo name is compared with who held that ticker on dated copies of Wikipedia's list (`data/index_companies.csv`). It also has to have prices from its time in the index and trade at least $10M a day back then. Anything nobody can vouch for is left out and printed. This caught two that used to be in the data: BBT (BB&T, but the prices were Beacon Financial's) and PARA (Paramount, but the prices were Parabolic Technologies').
- **Former members.** 264 companies left the index since 2013 and 103 of them have weeks in the backtest. Companies that were bought out or went bankrupt are mostly gone from Yahoo, so 14% of the index is still missing in January 2018 (it was 20%), 4% in January 2024 and 2% in January 2026. Yahoo deletes a company soon after a buyout: two of them (MKTX and OGN) vanished between two of my downloads 18 days apart, so `--fill-from` keeps their prices from the earlier one.
- **Frozen data.** `scripts/freeze_snapshot.py` saves a dated copy of everything a backtest reads. The row counts and hashes are in `data/snapshots/`, the prices themselves are too big for git.

## Portfolio rules (backtest and paper bot use the same code)

`select_portfolio` holds the top 20 at an equal share each, allows at most 8 from one sector (40%), and keeps a held stock as long as it's still in the top 40 so it doesn't trade on tiny rank changes. The paper bot also skips buying a stock that reports earnings in the coming week. The backtest charges 5 basis points per side on every trade.

## Results

**The honest version: on repaired data the top 20 made about 30% a year after costs from January 2024 to November 2026, against 17.9% for SPY, but the lead is still small enough to be luck.** From 2018 to 2023 it made 14.3% a year against 11.2% for SPY, with more risk, so for the risk taken it was no better than SPY.

Walk-forward: the model is refit every 26 weeks using only older data. The trees pick rows and columns at random, so every number is the average of 10 runs with different random seeds, with the lowest and highest in brackets. No run got picked and nothing was tuned for this. 2024 on is **not** a clean holdout anymore, I've looked at those years many times while testing ideas.

| Period | Strategy | Annual return | Sharpe | Sharpe over cash | Worst drop |
|---|---|---|---|---|---|
| 2018 to 2023 | **Top 20, after costs** | **+14.3%** (12.9 to 16.1) | 0.60 (0.55 to 0.65) | 0.53 (0.49 to 0.59) | -43% |
| 2018 to 2023 | Equal weight S&P 500 | +10.1% | 0.57 | 0.48 | -38% |
| 2018 to 2023 | SPY | +11.2% | 0.66 | 0.56 | -32% |
| 2024 to 2026 | **Top 20, after costs** | **+29.8%** (27.1 to 34.8) | 1.35 (1.26 to 1.50) | 1.15 (1.06 to 1.29) | -22% |
| 2024 to 2026 | Equal weight S&P 500 | +14.6% | 1.04 | 0.74 | -17% |
| 2024 to 2026 | SPY | +17.9% | 1.10 | 0.84 | -20% |

"Over cash" takes off what 13 week treasury bills paid, which is the usual way to count it. The book swaps about 65% to 68% of its stocks every week.

Ranking skill (information coefficient, the weekly rank correlation between the score and what actually happened): 0.023 in 2018 to 2023 (average t = 1.95) and 0.032 from 2024 on (average t = 2.53).

**Could it be luck?** I reshuffled the weekly results in 4 week blocks 10,000 times. The yearly gap here is the average weekly gap times 52.

| Period | Against | Gap a year | 95% range |
|---|---|---|---|
| 2018 to 2023 | SPY | +5.1 points | -8.9 to +21.4 |
| 2018 to 2023 | Equal weight S&P 500 | +5.7 points | -6.6 to +19.9 |
| 2024 to 2026 | SPY | +10.5 points | -4.1 to +25.4 |
| 2024 to 2026 | Equal weight S&P 500 | +13.7 points | +2.5 to +25.0 |

Three of the four ranges include zero. The one that doesn't comes from the years I've already looked at many times. 9 of the 10 runs also lost to SPY in 2024. The lead comes from 2025 and 2026. Year by year, all 10 runs also lost to SPY in 2018, 2022 and 2023, and the lead in the earlier period comes from 2019 to 2021.

**What the repairs changed.** The old number here was one run (+28.9%, and +18.2% for 2018 to 2023). The same old data gives anywhere from +24.6% to +35.6% just by changing the seed. The repairs added 12,795 stock-weeks for 39 companies and took out 665 that belonged to the wrong company. That moved the results by less than the seeds do, so I can't say it made them better or worse:

| Data | 2018 to 2023 | 2024 to 2026 |
|---|---|---|
| Before, 9 seeds | +16.8% (13.8 to 18.2) | +29.5% (24.6 to 35.6) |
| Repaired, 10 seeds | +14.3% (12.9 to 16.1) | +29.8% (27.1 to 34.8) |

The same seed can still end a point apart when the training uses a different number of threads. It happened to one of the ten.

The blend was picked over a plain regressor, LambdaRank, ridge and three one-feature rankers by its Sharpe on 2018 to 2023, on the data from before the repairs. I haven't redone that choice. Those older single-run numbers are in `models/ranker_metrics.json`, along with the curve in `models/ranker_holdout_curve.csv`. The numbers above are in `data/snapshots/2026-12-04.results.json`.

**Training on every trading day didn't work.** To let the model learn something new every single night, I tried one training row per stock per trading day (each labeled with the next 5 trading days) instead of one per week. Same model, same weekly backtest: the 2024 to 2026 return fell from +28.9% to +11.6% a year (IC 0.034 to 0.008), and 5x stronger regularization only got +10.3%. Those were single runs on the data from before the repairs, but the drop is much bigger than what a seed does. So the model learns from whole weeks, the same unit it trades. The option is still there (`train_ranker.py --every-day`) and is tested.

## Weekly retraining with a fair promotion check

`scripts/retrain_weekly.py` runs every Saturday from my dashboard's GitHub Action. It downloads prices up to that day and trains a challenger on everything **except the last 13 weeks**. Then it scores the challenger and the live model's twin (trained the same way) on those 13 weeks, which neither has seen. The challenger only replaces the live model if it ranks those weeks better, or if the live model is over half a year old. The version that actually trades is then refit on all data up to now.

## Never behind

- **Every weeknight** the paper bot's job runs `scripts/refit_nightly.py` before ranking. The night a new week's result comes in (at the Monday open that ends that week of holding), the live model is refit on everything known, days before the Saturday check. Quiet nights are skipped. A refit whose ranking of that night's stocks barely agrees with the current model (rank correlation under 0.5) is thrown away as a bad data night. Rankings themselves use fresh prices every night.
- **Every month** `.github/workflows/refresh-models.yml` in this repo downloads fresh data, retrains the v1 up/down models, runs the same promotion check on the ranker this app serves, and commits the models so Render redeploys with them.
- **Every Saturday** `.github/workflows/save-top-20.yml` ranks the S&P 500 on Friday's closing prices with the ranker this app serves and commits the top 20 as `models/front_page.json`. The monthly refresh does the same after a model change.

## Limits

- **Survivorship bias, partly fixed.** Companies that were bought out or went bankrupt are still missing, mostly in the early years, because Yahoo dropped their prices. That can still flatter every strategy in the tables, including the equal weight benchmark, which is why the model is compared against that benchmark and not just SPY.
- **A stock that stops trading while held** is now sold at its last price in the backtest instead of counting as 0%. It never happened in this data, because Yahoo deletes those companies completely, so the real losses are missing and not counted as flat.
- **Not the exact bot.** The paper bot skips stocks that report earnings that week and the backtest doesn't. Costs are a flat 5 basis points, and going back to equal shares each week is counted as free.
- **More risk than SPY.** The top 20 is more volatile than the index (21% to 29% a year vs 16% to 19%) and its worst drop from 2018 to 2023 was about 43%, against 32% for SPY.
- **2024 to 2026 is one market, and it's used up.** It was a strong period for stocks, and many ideas have been checked on it. Only the live paper trading weeks are truly new.
- **Paper trading first.** The plan is 3 months of live paper trading on Alpaca, judged against SPY over the same days, before trusting it with real money.
- **Not financial advice.** This is a personal project.

## Run it

```bash
pip install -r requirements.txt     # on macOS LightGBM also needs: brew install libomp
python scripts/download_data.py     # about a minute, prices up to today
python scripts/train_ranker.py      # about 6 minutes on 8 cores, writes models/ranker*.joblib and metrics
python scripts/freeze_snapshot.py --name 2026-12-04   # saves a dated copy so reruns use the same data
python scripts/measure_ranker.py --data data/snapshots/2026-12-04 --seeds 0,1,2,3,4 --out results   # several seeds, touches no models
pytest tests/ -q
```

The API serves the ranking at `GET /api/rank?ticker=AAPL` (or with no ticker, the top 20). It ranks the whole S&P 500 in the background after boot and refreshes every 6 hours.

## The front page

- **The saved list.** `scripts/save_front_page.py` writes `models/front_page.json`: the top 20, the date of the prices, the day it was made and the test results. It's built into the page, so it shows right away while the server is still ranking. The page swaps in the server's list when it answers, and says so when a list is more than 7 days old. The script refuses to save when fewer than 450 stocks got ranked or the prices are more than 5 days old.
- **The entrance.** On the first visit of a session every ranked symbol floats in, sorts into an A to Z wall, and the top 20 land on their rows (`frontend/src/entrance.ts`, about 2.3 seconds, any key, tap or scroll ends it). Only the top 20 have their rank saved, so nothing about the others' ranks is shown. It's skipped for links to a specific page and for reduced motion.
- **Only finished days.** The ranking leaves out today's prices until 4:30pm in New York, because half a day of trading looks like a quiet day to the model.
- **Whose results they are.** The numbers next to the list come from the newest `data/snapshots/*.results.json` whose kind of model and features match the ranker being served. They test the recipe, not one trained model. If the recipe changes, the page says there are no results for it yet. The model being served right now was trained before the price repair while the test used repaired prices, and the page says so until a newer model takes over.
- **Plain reasons.** `src/stock_predictor/plain_reasons.py` turns the ranker's short reasons into words for the page. A reason most of the list shares is said once above it.
- **Not the exact test portfolio.** The list is the plain top 20. The backtest and the paper bot also cap a sector at 8 stocks and keep a held stock while it's in the top 40.
