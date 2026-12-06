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
