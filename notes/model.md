# Model notes

## 2026-12-06: sector momentum (not started)
Tried to start the sector momentum idea but couldn't get data. download_data.py failed because every yfinance request got a 403 from the sandbox network proxy, so data/raw stayed empty and there was nothing to backtest. No configs run, no holdout looked at, nothing shipped. Idea put back to open. Needs the environment to allow Yahoo Finance hosts before the next run can do anything.

## 2026-12-06: sector momentum (ruled out)
Idea: add how the whole sector did (median stock return in the sector, ranked each week) as features. Data downloaded fine this time. All runs walk forward on 2018-2023 only, lgbm_blend, refit every 26 weeks, after-cost, same weekly table. My baseline on this basis comes out a bit lower than the saved metrics (0.661 vs 0.71) because I only fed it selection-year rows, so I compared everything against that.

| config | features added | IC | Sharpe | ann return | max drawdown |
|---|---|---|---|---|---|
| baseline | none | 0.0249 | 0.661 | 16.1% | -38.7% |
| A | sector_mom_63 | 0.0242 | 0.628 | 15.0% | -41.7% |
| B | sector_mom_21 + 63 | 0.0258 | 0.666 | 14.7% | -37.5% |
| C | sector_mom_63 + 126 | 0.0233 | 0.688 | 16.4% | -38.8% |

Verdict: nothing clearly beat the baseline. A lost on everything, B got IC and drawdown a touch better but lower return, C got Sharpe up 0.03 but IC down. Those gaps are well inside noise for 6 years, and the ranker already has stock-vs-sector features. 4 of 4 configs used, holdout never looked at, nothing shipped, no branch pushed.

## 2026-12-06: turnover-aware swaps (not shipped)
Idea: keep a holding unless the replacement scores clearly better than it. This is a portfolio rule change (approved idea), so it would have been held for a go anyway. I added a swap margin: a held stock that fell outside the top 40 only gets replaced if the new buy's score is higher by margin x the std of that week's scores. Scores are the same lgbm_blend walk forward scores for every config (refit every 26 weeks), so only the portfolio rule changes. Margin 0 reproduces the old rule (max weekly return diff 1e-4, from fill order at sector caps). Selection 2018-2023, after cost 5 bps/side.

| config | rule | sel IC | sel Sharpe | ann return | max DD | weekly turnover |
|---|---|---|---|---|---|---|
| baseline | keep top 40 | 0.0257 | 0.629 | 15.2% | -40.9% | 0.652 |
| A | keep top 60 | 0.0257 | 0.662 | 16.0% | -40.1% | 0.558 |
| B | margin 0.5 | 0.0257 | 0.667 | 15.5% | -38.8% | 0.511 |
| C | margin 1.0 | 0.0257 | 0.772 | 17.9% | -39.2% | 0.342 |
| D | top 60 + margin 0.5 | 0.0257 | 0.641 | 14.9% | -39.6% | 0.508 |

C won the selection years, so I looked at the holdout once for baseline vs C:

| | holdout IC | Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|
| baseline | 0.0327 | 1.437 | +32.2% | -22.5% | 0.679 |
| C | 0.0327 | 1.337 | +28.1% | -20.6% | 0.369 |

Verdict: less trading helps the cost bill a lot (turnover about halved) but it also holds stale picks, and on the holdout that gave up 4 points a year. IC doesn't change because scores are the same. Selection win didn't carry over, so by my rules it is not shipped. 4 of 4 configs used, no branch pushed, holdout not adjusted after. (My baseline selection Sharpe is 0.63 here vs 0.71 in the saved metrics because the data was refreshed since.)
