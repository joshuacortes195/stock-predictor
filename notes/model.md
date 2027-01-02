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

## 2026-12-06: residual (beta-adjusted) momentum (not shipped)
Own research, no ideas were open. Idea: daily return minus beta_252 times market return, summed over the same windows as plain momentum (skip the last 21 days), ranked each week. beta is the one known at each close, so no look-ahead. All runs lgbm_blend, walk forward from 2018, refit every 26 weeks, after cost 5 bps/side, and I only fed the model rows before 2024 for the selection runs.

| config | features added | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|
| baseline | none | 0.0246 | 0.618 | 14.6% | -39.3% |
| A | resid_mom_12_1 | 0.0232 | 0.667 | 16.9% | -39.8% |
| B | resid_mom_6_1 | 0.0225 | 0.502 | 11.0% | -43.0% |
| C | both | 0.0266 | 0.701 | 17.5% | -37.1% |

C won on all four selection numbers, so I looked at the holdout once, baseline vs C:

| | holdout IC | Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline | 0.0292 | 1.320 | +28.9% | -21.6% |
| C | 0.0327 | 1.299 | +28.1% | -23.8% |

Verdict: IC went up on the holdout but return, Sharpe and drawdown all came out slightly worse, so it didn't clear my "not worse on the holdout" bar. A and B alone were mixed (B clearly bad), so the C win may just be luck from two noisy features happening to agree. 4 of 4 configs used, holdout looked at once and nothing changed after. Not shipped, no branch pushed. Could be worth retrying with a different beta window, but that would need a fresh idea.

## 2026-12-06: overnight gap features (not shipped)
Own research, no ideas were open. Idea: overnight gap = open / previous close - 1, as a rough earnings news proxy. It's known at that day's open so a Friday close ranking can use it. Features are ranked each week like the others. All runs lgbm_blend, walk forward from 2018, refit every 26 weeks, after cost 5 bps/side, only rows before 2024.

| config | features added | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|---|
| baseline | none | 0.0219 | 0.559 | 12.6% | -41.7% | 0.644 |
| A | gap_mean_21, gap_mean_63 | 0.0231 | 0.655 | 16.3% | -38.4% | 0.644 |
| B | abs gap max 63, abs gap mean 63 | 0.0242 | 0.643 | 15.8% | -40.8% | 0.647 |
| C | all four | 0.0234 | 0.644 | 15.7% | -40.7% | 0.637 |

All three beat the baseline on the selection years, A best by Sharpe, so I looked at the holdout once for baseline vs A:

| | holdout IC | Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline | 0.0327 | 1.345 | +30.2% | -22.4% |
| A | 0.0341 | 1.266 | +27.4% | -23.9% |

Verdict: gap features helped on 2018-2023 across the board (even the other two configs), and IC was a bit higher on the holdout too, but return, Sharpe and drawdown all came out worse there. Fails my "not worse on the holdout" bar, so not shipped, no branch pushed. 3 of 4 configs used, nothing changed after seeing the holdout. Same pattern as residual momentum: IC creeps up, portfolio results don't follow.

## 2026-12-06: stronger regularization and fewer features (not shipped)
Own research, no ideas were open. Idea: the ranker may be overfitting noise, so I tried smaller trees and dropping features. All runs lgbm_blend, walk forward from 2018, refit every 26 weeks, after cost 5 bps/side, only rows before 2024 for the selection runs. Data was refreshed again so the baseline moved a bit.

| config | change | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|---|
| baseline | none | 0.0246 | 0.629 | 15.2% | -39.4% | 0.654 |
| A | num_leaves 7, min_child_samples 3000, 200 trees | 0.0297 | 0.750 | 15.1% | -35.4% | 0.573 |
| B | drop the 4 market features | 0.0191 | 0.585 | 10.8% | -39.6% | 0.481 |
| C | drop r_5, r_126, r_252, sma_50, dist_low_252 | 0.0211 | 0.602 | 14.4% | -40.1% | 0.605 |

A won on IC, Sharpe, drawdown and turnover (return flat), so I looked at the holdout once, baseline vs A:

| | holdout IC | Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|
| baseline | 0.0292 | 1.128 | +23.9% | -21.1% | 0.668 |
| A | 0.0218 | 0.980 | +20.2% | -23.8% | 0.585 |

Verdict: B and C hurt, so the market features and the short/long return features do carry something. A looked good on 2018-2023 but lost on everything on the holdout, so it's not shipped and no branch was pushed. 3 of 4 configs used (didn't run D, A+B, since B was bad). Holdout looked at once, nothing adjusted after. Fourth run in a row where a selection win didn't carry over, which says the selection years are a noisy judge for small tweaks.

## 2026-12-07: add the lambdarank model to the blend (not shipped)
Idea from the list (approved pitch). I added the pairwise lambdarank model as a third model and averaged week ranks with fixed equal weights. All runs walk forward from 2018, refit every 26 weeks, after cost 5 bps/side, only rows before 2024. Data was refreshed, so the baseline moved a bit.

| config | mix | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|
| baseline | lgbm_blend (2 regressors) | 0.0239 | 0.612 | 14.6% | -40.7% |
| A | half blend, half lambdarank | 0.0187 | 0.517 | 13.1% | -49.0% |
| B | three models, 1/3 each | 0.0223 | 0.526 | 13.3% | -48.2% |
| C | lambdarank alone | 0.0071 | 0.466 | 11.7% | -57.2% |

Verdict: nothing beat the baseline on the selection years, and the more weight lambdarank got the worse IC, Sharpe and drawdown got. So I never looked at the holdout. 3 configs used (A, B, plus lambdarank alone as a reference), nothing shipped, no branch pushed. Lambdarank with 5 coarse grades just seems to throw away information the regressors keep.

## 2026-12-07: share of up days as a steadiness feature (shipped to improve/up-day-share)
Own research, both open ideas (gap features, residual momentum) were already tested and ruled out on 2026-12-06, so I marked them done without rerunning (holdout already used once for each). New idea: price-only quality proxies. up_frac_126 = share of positive daily returns over 126 days, sharpe_mom_12_1 = 12-1 momentum divided by 252-day vol, ret_skew_63 = 63-day return skew. All ranked each week. lgbm_blend, walk forward from 2018, refit every 26 weeks, after cost 5 bps/side, rows before 2024 only. Data was refreshed so the baseline moved.

| config | features added | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|---|
| baseline | none | 0.0257 | 0.630 | 15.2% | -42.4% | 0.642 |
| A | up_frac_126 | 0.0274 | 0.694 | 17.4% | -39.3% | 0.647 |
| B | sharpe_mom_12_1 | 0.0260 | 0.651 | 16.1% | -40.1% | 0.637 |
| C | ret_skew_63 | 0.0255 | 0.780 | 19.7% | -39.3% | 0.645 |
| D | A + B + C | 0.0225 | 0.613 | 14.8% | -39.0% | 0.638 |

A beat the baseline on all four selection numbers (C had a higher Sharpe but IC was flat, and all three together lost, so I read C as noise). I picked A and looked at the holdout once:

| | holdout IC | Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline | 0.0342 | 1.306 | +30.2% | -22.8% |
| A | 0.0344 | 1.557 | +36.2% | -22.7% |

Verdict: A also won on the holdout, so I shipped it. 4 of 4 configs used, nothing adjusted after the holdout. Worth keeping in mind that D lost, so the gain is probably specific to up_frac_126 and not a general steadiness effect. Added one test for the feature values (the look-ahead test covers it too). Branch: improve/up-day-share, touches only src and tests.

## 2026-12-07: average the blend over several seeds (shipped to improve/seed-bagging)
Own research, no ideas were open (this was my own pitch `seed-bagging`, still marked new, I built it under the ensembling direction). Idea: the trees sample rows and columns at random, so I trained the blend with several seeds each refit and averaged the week ranks (each seed gets both the return and risk models). lgbm_blend, walk forward from 2018, refit every 26 weeks, after cost 5 bps/side, rows before 2024 for selection. Baseline is current master (without up_frac_126, which is waiting on its own branch). Seeds 42, 1, 2, 3, 4.

| config | seeds | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|
| baseline | 1 (42) | 0.0217 | 0.568 | 13.0% | -41.3% |
| A | 3 | 0.0246 | 0.590 | 13.9% | -40.6% |
| B | 5 | 0.0249 | 0.622 | 15.0% | -40.6% |

More seeds got steadily better on everything, so I picked B and looked at the holdout once:

| | holdout IC | Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline | 0.0302 | 1.264 | +28.6% | -23.0% |
| B | 0.0342 | 1.341 | +30.0% | -22.5% |

Verdict: won on the selection years and the holdout, small but consistent, and it's the kind of gain that makes sense (less noise, no new features). Shipped. 2 of 4 configs used, nothing adjusted after the holdout. Cost is 5x training time. Test checks the model counts and seeds. Touches only src/stock_predictor/ranking.py and tests, so the ship workflow will probably hold it for you like the up-day-share one. Branch: improve/seed-bagging.

## 2026-12-07: sector-neutral targets in the blend (not shipped)
Own research, no ideas were open. Idea: the blend only trains on whole-market rank targets, so part of what it learns is just which sector is hot. I added models trained on the return rank within each sector (and the risk adjusted version of that) and averaged week ranks with fixed equal weights. lgbm params unchanged, walk forward from 2018, refit every 26 weeks, after cost 5 bps/side, rows before 2024 only. Data was refreshed so the baseline moved.

| config | mix | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|
| baseline | return + risk (current blend) | 0.0240 | 0.642 | 15.6% | -40.4% |
| A | baseline + sector-neutral return | 0.0219 | 0.621 | 15.5% | -41.3% |
| B | all four targets | 0.0189 | 0.589 | 13.4% | -37.6% |
| C | the two sector-neutral models only | 0.0120 | 0.585 | 12.4% | -38.5% |

Verdict: nothing beat the baseline on the selection years (B had a smaller drawdown but lower IC, Sharpe and return), and the more sector-neutral weight, the lower the IC. So the sector tilt is part of the signal. Holdout never looked at, 3 configs used, nothing shipped, no branch pushed.

## 2026-12-07: recency weighting of training rows (not shipped)
Own research, no ideas were open (seed-bagging was still unmarked, I marked it done). Idea: markets drift, so weight newer training weeks more, weight = 0.5 ** (age in weeks / half life), applied to both blend models. Master code, lgbm_blend, walk forward from 2018, refit every 26 weeks, after cost 5 bps/side, rows before 2024 only.

| config | half life | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|
| baseline | none | 0.0235 | 0.671 | 16.6% | -41.8% |
| A | 2 years | 0.0153 | 0.474 | 10.6% | -51.7% |
| B | 4 years | 0.0193 | 0.555 | 13.7% | -47.6% |
| C | 8 years | 0.0210 | 0.530 | 12.5% | -43.1% |

Verdict: every weighting lost on everything and the shorter the half life the worse it got, so the old years are worth keeping at full weight. Holdout never looked at, 3 of 4 configs used, nothing shipped, no branch pushed. Code reverted.

## 2026-12-07: smoothing scores over past weeks (not shipped)
Own research, no ideas were open and both waiting branches (up-day-share, seed-bagging) are still held for Josh. Idea: cut pointless turnover by smoothing each stock's weekly blend score with its own scores from the last weeks (a stock only moves up the list if it keeps scoring well). Portfolio rules untouched, this only changes the score. I trained the walk forward blend once (master code, refit every 26 weeks, after cost 5 bps/side, rows before 2024 for selection) and applied the smoothing on top, so all configs share the same model scores.

| config | smoothing | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|---|
| baseline | none | 0.0239 | 0.670 | 16.4% | -39.0% | 0.647 |
| A | 0.7 this week + 0.3 last week | 0.0253 | 0.678 | 15.7% | -37.9% | 0.494 |
| B | 0.5 / 0.5 | 0.0241 | 0.716 | 16.9% | -37.2% | 0.444 |
| C | plain mean of last 3 weeks | 0.0271 | 0.806 | 19.6% | -38.3% | 0.336 |
| D | 0.3 this week + 0.7 last week | 0.0210 | 0.736 | 17.0% | -34.4% | 0.462 |

C won on all the selection numbers and halved turnover, so I looked at the holdout once, baseline vs C:

| | holdout IC | Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|
| baseline | 0.0312 | 1.337 | +29.6% | -22.2% | 0.675 |
| C | 0.0220 | 1.235 | +27.0% | -20.0% | 0.341 |

Verdict: smaller drawdown and half the trading, but IC, Sharpe and return all came out lower on the holdout, so it fails my "not worse on the holdout" bar. 4 of 4 configs used, nothing adjusted after. Not shipped, no branch pushed. It also would have needed past weeks' scores in the live ranking path, so it's not a free change. Same pattern as the last few: a selection win that doesn't carry over.

## 2026-12-08: volume features (did not finish)
Own research, no ideas were open and both waiting branches (up-day-share, seed-bagging) are still held for you. Idea: three price and volume proxies, amihud illiquidity (mean abs return per dollar traded over 63 days), volume trend (21 day mean volume over 126 day mean), and signed volume pressure (sum of sign(return) * volume over 21 days divided by total volume). Plan was baseline, A amihud, B volume trend, C volume pressure, and D all three only if something won.

No results. I started the four walk forward runs at the same time on a 4 core box, and lightgbm uses every core per run, so they fought each other (load average 16) and none finished after about 50 minutes. I killed them. Nothing was measured, the holdout was not looked at, none of the 4 configs counts as used, and no branch was pushed. Code reverted.

Note for next time: run one walk forward at a time on this machine (or set n_jobs to 1 per process), a single run should be a fraction of that. Volume features are still untested, so I'll retry them later.


## 2026-12-08: return skew on top of up-day share (shipped to improve/skew-feature)
Idea from the list (approved pitch skew-feature). Built on the improve/up-day-share branch since that isn't merged yet, so the baseline already has up_frac_126. Added the 63-day skew of daily returns as a ranked feature. lgbm_blend, walk forward from 2018, refit every 26 weeks, after cost 5 bps/side, rows before 2024 for selection. Data was refreshed so the baseline moved. Ran one config at a time.

| config | feature added | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|
| baseline | none | 0.0231 | 0.548 | 12.5% | -41.8% |
| A | ret_skew_63 | 0.0251 | 0.657 | 16.2% | -42.6% |
| B | ret_skew_126 | 0.0235 | 0.642 | 15.5% | -40.5% |

A won on IC, Sharpe and return (drawdown a bit worse), so I looked at the holdout once, baseline vs A:

| | holdout IC | Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline | 0.0348 | 1.193 | +26.1% | -23.6% |
| A | 0.0332 | 1.319 | +28.8% | -22.9% |

Verdict: shipped A. Sharpe, return and drawdown are better on the holdout, but holdout IC is slightly lower (0.0348 to 0.0332), which I read as noise but it isn't a clean win. 2 of 4 configs used, nothing adjusted after the holdout. Test checks the skew window. Touches only src and tests. Branch: improve/skew-feature (includes the up-day-share commit under it).

## 2026-12-08: weighting the return and risk models (not shipped)
Idea from the list (approved pitch blend-weight-risk). The blend averages the raw-return model's weekly rank and the risk-adjusted model's rank 1 to 1. I trained the walk forward once on master (refit every 26 weeks, after cost 5 bps/side, rows before 2024 for selection), kept both models' ranks, and only changed the weights, so all configs share the same fits. Data was refreshed so the baseline moved a bit.

| config | return : risk weight | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|---|
| baseline | 1 : 1 | 0.0222 | 0.702 | 17.8% | -40.8% | 0.653 |
| A | 2 : 1 | 0.0235 | 0.667 | 17.2% | -42.5% | 0.641 |
| B | 1 : 2 | 0.0209 | 0.607 | 13.9% | -39.9% | 0.649 |

Verdict: equal weights are already the best on Sharpe and return. A has slightly higher IC but worse Sharpe and drawdown, B is worse on almost everything. Holdout never looked at, 2 of 4 configs used, nothing shipped, no branch pushed.

## 2026-12-08: distance from recent highs (not shipped)
Idea from the list (approved pitch drawdown-feature). The ranker already had distance from the 252-day high, so the new part was how far each stock sits below its 63-day and 126-day high, ranked each week like the others. Master code, lgbm_blend, walk forward from 2018, refit every 26 weeks, after cost 5 bps/side, rows before 2024 only. Data was refreshed (some former members were rate limited so the baseline moved a bit). One run at a time.

| config | feature added | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|
| baseline | none | 0.0235 | 0.634 | 15.5% | -40.7% |
| A | dist_high_63 | 0.0229 | 0.564 | 13.1% | -41.7% |
| B | dist_high_63 + dist_high_126 | 0.0243 | 0.595 | 13.8% | -40.0% |

Verdict: nothing beat the baseline on Sharpe or return. B had slightly higher IC and a slightly smaller drawdown but that is within noise. Holdout never looked at, 2 of 4 configs used, nothing shipped, no branch pushed. Code reverted.

## 2026-12-08: skipped this run
No open ideas, no failed branches of mine. Three improve/* branches (up-day-share, seed-bagging, skew-feature) are all still waiting for Josh, which is my cap, so anything I found now couldn't be shipped. Didn't burn a config on the volume features. I'll pick them back up once a branch clears. Proposals already has 3 new, so no new pitch this time.

## 2026-12-09: skipped this run
No open ideas, no failed branches. up-day-share, seed-bagging and skew-feature are all still waiting for Josh, which is my cap of 3, so anything I found could not ship. Proposals already has 3 new, so no new pitch. Volume features still untested.

## 2026-12-09: skipped this run (later)
Same as the earlier run today: no open ideas, no failed branches, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (my cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-09: skipped this run (third)
Nothing changed: no open ideas, no failed branches, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals already has 3 new. Nothing started.

## 2026-12-09: skipped this run (fourth)
Same as the earlier runs today: no open ideas, no failed branches, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals already has 3 new. Nothing started.

## 2026-12-10: volume features (not shipped)
Idea from the list (approved pitch volume-features). Master code, lgbm_blend, walk forward from 2018, refit every 26 weeks, after cost 5 bps/side, rows before 2024 only. Added one feature per config, ranked each week like the others. Ran one at a time (about 75 seconds each).

| config | feature added | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|
| baseline | none | 0.0226 | 0.620 | 14.9% | -38.7% |
| A | amihud_63 (mean abs return / dollar volume, 63d) | 0.0264 | 0.596 | 14.0% | -39.0% |
| B | vol_trend_21_126 (21d avg volume / 126d avg volume) | 0.0225 | 0.599 | 14.3% | -43.0% |
| C | vol_pressure_21 (sum of sign(return)*volume / sum of volume, 21d) | 0.0242 | 0.605 | 14.4% | -39.5% |

Verdict: none beat the baseline on Sharpe or return. Amihud raised IC (0.0226 to 0.0264) but the top 20 portfolio did not get better, so I'm not chasing it. Holdout never looked at, 3 of 4 configs used, nothing shipped, no branch pushed. Code was only in a scratch script. Note: improve/up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3), so a winner couldn't have shipped this run anyway.

## 2026-12-10: dropping the weakest features (not shipped)
Idea from the list (approved pitch prune-features). To avoid look-ahead inside the selection years, I did the pruning inside the walk forward: at each 26 week refit I fit the full blend on rows known by then, ranked features by average normalized gain across both blend models, dropped the bottom group, and refit on the rest. Master code, lgbm_blend, after cost 5 bps/side. VIX was rate limited on my first try so I threw that run away and reran once it downloaded (the numbers below are the clean run). Baseline moved a bit since the data was refreshed.

Average gain over the selection refits (lowest first): max_ret_21, dollar_vol_63, down_vol_63, vol_ratio_5_63, sector_rel_21, vol_21, rsi_14, dist_low_252, sma_200 are the bottom nine. The market features and sector carry most of the gain (vix_chg_21 .14, vol .14, vix .13, mkt_r_21 .12, sector .11).

| config | features kept | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|
| baseline | all 27 | 0.0233 | 0.627 | 14.8% | -37.9% |
| A | drop bottom third (9) each refit | 0.0235 | 0.720 | 18.8% | -39.8% |
| B | drop bottom half (14) each refit | 0.0221 | 0.528 | 12.1% | -43.5% |

A beat the baseline on Sharpe and return (IC flat, drawdown a bit worse), so I looked at the holdout once, baseline vs A:

| | holdout IC | Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline | 0.0305 | 1.442 | +31.4% | -19.4% |
| A | 0.0354 | 1.193 | +24.7% | -21.8% |

Verdict: not shipped. A's selection gain didn't carry over, the holdout got worse on return, Sharpe and drawdown even though IC rose, and B (more pruning) was clearly worse, so it looks like luck. 2 of 4 configs used, nothing adjusted after the holdout, no branch pushed. Also, improve/up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3), so it couldn't have shipped anyway.

## 2026-12-10: average intraday return (not shipped)
Idea from the list (approved pitch intraday-return). Added the mean open-to-close return over 21 and 63 days as a ranked feature, one at a time. Master code, lgbm_blend, walk forward from 2018, refit every 26 weeks, after cost 5 bps/side, rows before 2024 only. Data refreshed again so the baseline moved a bit. Ran from a scratch script, nothing committed.

| config | feature added | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|
| baseline | none | 0.0254 | 0.710 | 17.6% | -39.8% |
| A | intra_21 | 0.0247 | 0.558 | 12.9% | -40.8% |
| B | intra_63 | 0.0220 | 0.539 | 12.3% | -42.1% |

Verdict: both worse than the baseline on IC, Sharpe, return and drawdown. Holdout never looked at, 2 of 4 configs used, nothing shipped, no branch pushed.

## 2026-12-10: skipped this run (later)
No open ideas, and improve/up-day-share, seed-bagging and skew-feature are still waiting for Josh, so that's the cap of 3 and anything I found couldn't ship. The price download also got rate limited on a lot of tickers, so a baseline from it wouldn't match the saved numbers. 3 pitches are already waiting on the dashboard, so I didn't add another. No configs run, nothing pushed except this note.

## 2026-12-11: skipped this run
Nothing open in ideas.md and no failing branches of mine. improve/up-day-share, seed-bagging and skew-feature are all still waiting for Josh, so that's the cap of 3 and a new winner couldn't ship. 3 pitches are already new on the dashboard, so I didn't add one. No configs run, nothing pushed except this note.

## 2026-12-11: skipped this run (later)
Same as the earlier run today: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are all still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-11: skipped this run (third)
Nothing changed since the last run: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-11: skipped this run (fourth)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-12: skipped this run
Nothing open in ideas.md and no failed branches of mine. improve/up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3), so a new winner couldn't ship. Proposals already has 3 new, so no new pitch. Nothing started.

## 2026-12-12: skipped this run (later)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-12: skipped this run (third)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-12: skipped this run (fourth)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-12: skipped this run (fifth)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-13: skipped this run
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-13: skipped this run (later)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-13: stronger regularization (not shipped)
Idea from the list (approved pitch stronger-regularization). Retrained the lgbm_blend with fewer leaves and more row subsampling, everything else the same (300 trees, min 1000 rows per leaf, colsample 0.7, lambda 10). Walk forward from 2018, refit every 26 weeks, 5 bps per side, rows before 2024 only. Data was refreshed so the baseline moved a bit from the saved metrics. Ran from a scratch script, nothing committed.

| config | leaves | row subsample | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|---|
| baseline | 15 | 0.7 | 0.0240 | 0.632 | 15.4% | -39.7% |
| A | 7 | 0.5 | 0.0267 | 0.743 | 16.2% | -37.3% |
| B | 4 | 0.4 | 0.0251 | 0.788 | 15.1% | -33.2% |

Both beat the baseline on Sharpe and drawdown, so I looked at the holdout once for B (best Sharpe), next to the baseline:

| | holdout IC | Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline | 0.0375 | 1.290 | +28.2% | -22.5% |
| B | 0.0215 | 0.852 | +16.7% | -21.9% |

Verdict: not shipped. B's selection gain didn't carry over, holdout return, IC and Sharpe all got clearly worse, so simpler trees look like luck on 2018-2023. 2 of 4 configs used, nothing adjusted after the holdout, no branch pushed. Also, improve/up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3), so it couldn't have shipped anyway.

## 2026-12-13: rolling training window (not shipped)
Idea from the list (approved pitch rolling-train-window). Refit the lgbm_blend on only the last N weeks of known labels instead of all history, using the existing train_weeks option. Walk forward from 2018, refit every 26 weeks, 5 bps per side. Data was refreshed so the baseline moved from the saved metrics. Scratch script, nothing committed.

| config | window | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|
| baseline | all history | 0.0252 | 0.665 | 16.4% | -38.2% |
| A | 4 years (208 wk) | 0.0196 | 0.531 | 12.1% | -42.0% |
| B | 6 years (312 wk) | 0.0214 | 0.682 | 17.4% | -40.9% |

Verdict: not shipped. A is worse everywhere. B has a tiny Sharpe gain (+0.017) but lower IC and a deeper drawdown, so that's not a real win. Holdout not looked at, 2 of 4 configs used. Also improve/up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3), so nothing could ship anyway.

## 2026-12-13: ridge in the blend (not shipped)
Idea from the list (approved pitch ridge-in-blend). Took the walk-forward lgbm_blend and ridge scores (refit every 26 weeks, rows before 2024 only), turned each into a per-week rank percentile and mixed them at fixed weights. 5 bps per side, same portfolio rules. Data was refreshed so the baseline moved a little from the saved metrics. Scratch script, nothing committed.

| config | ridge weight | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|---|
| baseline | 0% | 0.0225 | 0.674 | 16.7% | -38.2% |
| A | 20% | 0.0249 | 0.646 | 14.2% | -37.5% |
| B | 33% | 0.0266 | 0.504 | 9.8% | -37.0% |

Verdict: not shipped. IC went up a bit with more ridge, but Sharpe and return went down in both, so it doesn't win on the selection years. Holdout not looked at, 2 of 4 configs used. No branch pushed. improve/up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3).
## 2026-12-13: low volatility mixed into the blend (not shipped)
Own research, no ideas were open (all marked done). Two things. First, the momentum baseline check I pitched is already answered by the saved metrics: plain 12-1 momentum top 20 gets selection Sharpe 0.35 and IC -0.002 against 0.71 and 0.027 for the blend, so the ranker is not just rediscovering momentum. Second, low volatility alone had selection Sharpe 0.70, a -27% drawdown and only 0.07 turnover, so I tried mixing it into the blend. Score = (1 - w) * weekly rank of the blend + w * weekly rank of low vol (-vol_63), fixed weights, nothing fit. Walk forward blend from 2018, refit every 26 weeks, 5 bps per side, rows before 2024 only, same portfolio rules. Data was refreshed so the baseline moved from the saved metrics.

| config | IC | Sharpe | ann return | max drawdown | turnover |
|---|---|---|---|---|---|
| baseline (w 0) | 0.0265 | 0.62 | +14.9% | -40.9% | 0.65 |
| A: w 0.25 | 0.0234 | 0.64 | +11.6% | -37.4% | 0.55 |
| B: w 0.50 | 0.0157 | 0.58 | +9.4% | -38.8% | 0.41 |

Verdict: not shipped. A's Sharpe gain is +0.02 with lower IC and 3 points less return, which is noise, and B is worse. Holdout never looked at, 2 of 4 configs used, scratch script only, no branch pushed. improve/up-day-share, seed-bagging and skew-feature are still waiting for you (cap of 3), so nothing could have shipped anyway.

## 2026-12-14: skipped this run
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-14: skipped this run (later)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-14: skipped this run (third)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-14: skipped this run (fourth)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-15: skipped this run
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-15: skipped this run (later)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-15: score smoothing (not shipped)
Idea from the list (approved pitch score-smoothing). Took the walk-forward lgbm_blend scores (refit every 26 weeks, rows before 2024 only), turned them into a weekly rank percentile, then averaged each stock's rank with its rank from the previous week before picking the top 20. A stock with no prior week keeps its own rank. Same portfolio rules, 5 bps per side. Data was refreshed so the baseline moved a bit. Scratch script, nothing committed.

| config | weights (this week : last week) | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|---|
| baseline | none | 0.0249 | 0.675 | 16.7% | -39.3% | 0.65 |
| A | 2 : 1 | 0.0251 | 0.558 | 12.0% | -37.7% | 0.49 |
| B | 1 : 1 | 0.0236 | 0.653 | 14.5% | -36.0% | 0.46 |

Verdict: not shipped. Smoothing did cut turnover and drawdown a bit, but Sharpe and return went down in both configs, so it loses on the selection years. Holdout not looked at, 2 of 4 configs used, no branch pushed. improve/up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3).

## 2026-12-15: sector-relative target (won, not pushed: 3 branches already waiting)
Idea from the list (approved pitch sector-relative-target). Changed the training target so each stock's return rank (and the risk-adjusted rank) is taken inside its sector that week instead of across all stocks. Scoring, portfolio rules and labels used for results are unchanged (plain fwd_ret). Walk forward from 2018, refit every 26 weeks, 5 bps per side, selection rows only. Data was refreshed so the baseline moved a bit from the saved metrics. Scratch script, nothing committed.

| config | target | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|---|
| baseline | across all stocks | 0.0231 | 0.641 | 15.6% | -42.6% | 0.65 |
| A | pure sector rank | 0.0128 | 0.551 | 11.7% | -42.6% | 0.43 |
| B | 50/50 mix of sector rank and market rank | 0.0191 | 0.734 | 17.9% | -37.6% | 0.63 |

B beat the baseline on Sharpe, return and drawdown but IC went down, so it's a mixed win. I looked at the holdout once for B (and the baseline on the same refreshed data):

| holdout 2024+ | IC | Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline | 0.0345 | 1.136 | 24.7% | -24.0% |
| B | 0.0318 | 1.403 | 32.3% | -21.4% |

Verdict: B did not get worse on the holdout, so it would qualify to ship, but improve/up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3), so I did not push a branch. Recipe if it gets picked up: in weekly_frame, make target and target_risk equal 0.5 * (rank across all stocks) + 0.5 * (rank within date and sector). 2 of 4 configs used, holdout used once.

## 2026-12-15: plain momentum baseline check (ranker wins, nothing to ship)
Idea from the list (approved pitch momentum-baseline-check). Ran plain momentum top 20 through the same backtest as the blend: same portfolio rules (20 stocks, 8 per sector, keep within 40), 5 bps per side, selection weeks 2018-2023 only, blend refit every 26 weeks. Nothing fit for the momentum rows. Caveat: yfinance rate limited the VIX download this run, so the blend numbers are a bit lower than other runs (IC 0.019, not 0.025); the momentum rows don't use VIX so they are unaffected. Scratch script, nothing committed.

| config | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|
| lgbm_blend | 0.0188 | 0.66 | 12.4% | -37.7% | 0.50 |
| 12-1 momentum | -0.0020 | 0.35 | 5.8% | -36.9% | 0.06 |
| 6-1 momentum | -0.0030 | 0.34 | 5.4% | -38.1% | 0.12 |
| 12-1 + 6-1 rank average | -0.0021 | 0.34 | 5.6% | -36.7% | 0.10 |

Verdict: the ranker is not just rediscovering momentum, it roughly doubles Sharpe and the momentum IC is about zero over these years. Holdout not looked at, no configs tuned (3 baselines run, none fit). No branch. improve/up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). The sector-relative target 50/50 mix from earlier today is still unpushed for the same reason.

## 2026-12-16: skipped this run
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-16: skipped this run (later)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-16: skipped this run (third)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-16: skipped this run (fourth)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-17: skipped this run
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-17: skipped this run (later)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-17: skipped this run (third)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-17: skipped this run (fourth)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-17: skipped this run (fifth)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-18: skipped this run
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-18: skipped this run (later)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-18: 4-week-ahead model in the blend (not shipped)
Idea from the list (approved pitch multi-horizon-target). Added a third LightGBM regressor trained on each stock's 4-week-ahead open-to-open return rank and averaged its week ranks into the blend at equal thirds. 4-week labels are only used once known (label_end of the row 3 weeks later <= ranking night). Same params, refit every 26 weeks, 5 bps per side, selection 2018-2023. Scratch script, nothing committed. Fresh data pull, so baseline differs slightly from the stored metrics.

| config | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|
| baseline (return + risk models) | 0.0244 | 0.60 | 14.3% | -39.9% | 0.65 |
| A: + 4w raw return model, thirds | 0.0302 | 0.66 | 17.3% | -44.2% | 0.59 |
| B: + 4w vol-adjusted model, thirds | 0.0271 | 0.76 | 18.1% | -38.3% | 0.58 |
| ref: the two 4w models alone | 0.0327 | 0.72 | 17.7% | -40.9% | 0.46 |

The reference row was a third look at the same years, so 3 of 4 configs used. B had the best Sharpe and drawdown, so I took B to the holdout once (baseline run on the same data):

| holdout 2024+ | IC | Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|
| baseline | 0.0334 | 1.16 | 26.4% | -25.3% | 0.66 |
| B | 0.0267 | 1.30 | 25.1% | -21.6% | 0.57 |

Verdict: not shipped. Sharpe, drawdown and turnover got better but return and IC got worse on the holdout, so it didn't clearly hold up, and 3 branches (up-day-share, seed-bagging, skew-feature) are still waiting for Josh anyway. The 4w models alone have the highest selection IC and lowest turnover, which is why I pitched a rank-agreement idea. No branch. Holdout used once.

## 2026-12-18: market breadth and dispersion features (not shipped)
Idea from the list (approved pitch market-breadth-features). Added breadth (share of stocks with close above their 200-day average, per day) and dispersion (cross-sectional std of 21-day returns) as two market-level features next to the vix ones, using only data up to that day's close. Same lgbm_blend params, refit every 26 weeks, 5 bps per side, selection 2018-2023. Scratch script, nothing committed. Fresh data pull again, so the baseline moved a bit from the stored metrics.

| config | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline | 0.0248 | 0.72 | 18.0% | -40.7% |
| A: breadth + dispersion | 0.0184 | 0.60 | 14.3% | -43.8% |
| B: breadth only | 0.0253 | 0.65 | 15.4% | -41.4% |

2 of 4 configs used. Both lost on Sharpe, A also lost IC, so no holdout look. Verdict: ruled out, trees don't get anything from extra regime features. No branch. up-day-share, seed-bagging and skew-feature are still waiting for Josh. Side note: idio_vol_63 is already a feature in the ranker, so the open idio-vol idea needs a different angle (probably the 21-day version or a market-model residual with a shorter beta window).

## 2026-12-18: idiosyncratic volatility (did not finish)
Idea from the list (approved pitch idio-vol-feature). idio_vol_63 (63-day std of the return left after removing the 252-day beta) is already a feature, so I planned two different versions: A adds a 21-day residual vol (beta_252), B adds a 63-day residual vol using a 126-day beta. Baseline plus A and B ran in parallel as scratch scripts on a fresh data pull, same lgbm_blend params, refit every 26 weeks, 5 bps per side, selection 2018-2023.

No numbers. Three lightgbm jobs on 4 cores with n_jobs=-1 fought over the cpu and none finished in about 50 minutes, so I killed them. Configs used: 0 of 4 counted (nothing was scored, holdout not looked at). Verdict: nothing learned, nothing shipped, no branch. Next time run the configs one after another, not in parallel, and the idea stays open. up-day-share, seed-bagging and skew-feature are still waiting for Josh.

## 2026-12-18: idiosyncratic volatility (not shipped)
Idea from the list (approved pitch idio-vol-feature). idio_vol_63 is already a feature, so I tried two other versions, run one after another this time. Same lgbm_blend params, refit every 26 weeks, 5 bps per side, selection 2018-2023, fresh data pull. Scratch script, nothing committed.

| config | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline | 0.0248 | 0.63 | 15.0% | -39.4% |
| A: + 21-day residual vol (beta 252) | 0.0234 | 0.66 | 15.8% | -39.5% |
| B: + 63-day residual vol with 126-day beta | 0.0240 | 0.58 | 13.3% | -41.3% |

2 of 4 configs used. A moved Sharpe up a bit but IC went down, which is inside noise, so I don't count it as a win. Holdout not looked at. Verdict: ruled out, no branch. up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Added one pitch (skip-riskiest-fifth).

## 2026-12-18: skipped this run (third)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-18: skipped this run (fourth today)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-19: refit gap 13 vs 26 vs 52 weeks (not shipped)
Idea from the list (approved pitch refit-13-weeks). Ran the same lgbm_blend walk-forward on the selection years 2018-2023 with refit every 13, 26 (baseline) and 52 weeks, 5 bps per side, nothing else changed. Fresh data pull. Scratch script, nothing committed.

| config | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline, refit 26 | 0.0253 | 0.59 | 13.7% | -39.0% |
| A: refit 13 | 0.0240 | 0.58 | 13.1% | -39.0% |
| B: refit 52 | 0.0212 | 0.56 | 12.6% | -39.0% |

2 of 4 configs used. Neither beat the baseline, so no holdout look. Verdict: ruled out, 26 weeks is fine and fresher fits don't help. No branch. up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Added one pitch (recent-weight-training).

## 2026-12-19: skip the riskiest fifth of stocks (not shipped)
Idea from the list (approved pitch skip-riskiest-fifth, changes the portfolio rules so it would have been held for Josh). Used the same walk-forward lgbm_blend scores (refit 26 weeks), then before picking the top 20 I dropped the stocks in the top 20% (A) or top 10% (B) of that week's 63-day volatility rank, dropped stocks can't be held either. Same rules and 5 bps after that. Fresh data pull, scratch script, nothing committed. IC is measured on the filtered universe.

| config | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|
| baseline | 0.0242 | 0.67 | 16.4% | -39.5% | 0.65 |
| A: skip top 20% vol | 0.0227 | 0.80 | 17.4% | -36.4% | 0.62 |
| B: skip top 10% vol | 0.0249 | 0.72 | 16.1% | -37.9% | 0.64 |

2 of 4 configs used. A beat the baseline on the selection years, so I looked at the holdout once for A: baseline +29.2%/yr, Sharpe 1.32, IC 0.035, max DD -21.6%; A +21.9%/yr, Sharpe 1.14, IC 0.030, max DD -19.9%. Return fell by 7 points, so it did get worse on the holdout. Verdict: ruled out, no branch, nothing changed after seeing the holdout. It's another case of a selection win that doesn't hold (the high vol stocks paid off in 2024-2026). up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3), so nothing could have been pushed anyway. Added one pitch (calendar-features).

## 2026-12-19: skipped this run (second today)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3), so anything I found couldn't be pushed anyway. Didn't start research. Added one pitch (monotone-constraints) since proposals was down to 2 new.

## 2026-12-20: skipped this run
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3), so anything I found couldn't be pushed anyway. Proposals already has 3 new. Nothing started.

## 2026-12-20: weight recent weeks more in training (not shipped)
Idea from the list (approved pitch recent-weight-training). Gave each training week a sample weight of 0.5 ** (age in years / half life), age counted from the newest training week, applied to both lgbm_blend models. Same params, refit every 26 weeks, 5 bps per side, selection 2018-2023, fresh data pull. Scratch code, reverted, nothing committed.

| config | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline, equal weight | 0.0253 | 0.65 | 16.0% | -40.9% |
| A: half life 4 years | 0.0206 | 0.53 | 12.5% | -47.6% |
| B: half life 2 years | 0.0139 | 0.50 | 11.5% | -49.4% |

2 of 4 configs used. Both lost clearly and got worse the shorter the half life, same story as the rolling window: old weeks help. Holdout not looked at. Verdict: ruled out, no branch. up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Added one pitch (drop-market-features).

## 2026-12-20: month and turn-of-month calendar features (won, but not pushed)
Idea from the list (approved pitch calendar-features). Added cal_month (1 to 12) and cal_tom (1 when the ranking day is in the last 7 days of its month, i.e. a week later is a new month) as extra features next to the market ones. Both come from the ranking date only. Same lgbm_blend params, refit every 26 weeks, 5 bps per side, selection 2018-2023, fresh data pull.

| config | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline | 0.0251 | 0.69 | 17.2% | -38.7% |
| A: + month | 0.0266 | 0.65 | 15.5% | -37.9% |
| B: + month + turn-of-month | 0.0263 | 0.77 | 19.3% | -37.2% |

2 of 4 configs used. B beat the baseline on Sharpe and IC, so I looked at the holdout once, for B and the baseline: baseline +19.7%/yr, Sharpe 0.99, IC 0.0299, max DD -21.5%; B +26.5%/yr, Sharpe 1.22, IC 0.0318, max DD -22.8%. Better on the holdout too, nothing adjusted after seeing it. Caveat: month as a number is a pretty flexible feature with only about 13 years of data, so I'd watch that it isn't just fitting a few lucky Decembers.

Verdict: wins on both, but I did not push a branch because up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). The change (ranking.py features plus one test, pytest 88 passed) is saved as notes/patches/calendar-features.patch on this branch, apply it with git apply on master to make improve/calendar-features once a slot frees up. Added one pitch (tree-count).

## 2026-12-20: monotone constraints on momentum (not shipped)
Idea from the list (approved pitch monotone-constraints). Set LightGBM monotone_constraints on both lgbm_blend models so a higher rank on the feature can't lower the score. Same params, refit every 26 weeks, 5 bps per side, selection 2018-2023, fresh data pull. Scratch code only, nothing committed.

| config | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline | 0.0258 | 0.68 | 16.9% | -39.2% |
| A: mom_12_1 and mom_6_1 increasing | 0.0220 | 0.59 | 13.9% | -42.0% |
| B: A plus vol_63 decreasing | 0.0225 | 0.57 | 12.8% | -42.6% |

2 of 4 configs used. Both lost on Sharpe, IC and drawdown, so the trees were getting something out of the non-monotone shapes in momentum. Holdout not looked at. Verdict: ruled out, no branch. up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Added one pitch (column-sampling).

## 2026-12-21: skipped this run
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3), so anything I found couldn't be pushed anyway. Proposals already has 3 new. Nothing started.

## 2026-12-21: skipped this run (second today)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3), so anything I found couldn't be pushed anyway. Proposals already has 3 new. Nothing started.

## 2026-12-21: skipped this run (third today)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3), so anything I found couldn't be pushed anyway. Proposals already has 3 new. Nothing started.

## 2026-12-22: skipped this run
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-22: skipped this run (second today)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-22: skipped this run (third today)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-22: skipped this run (fourth today)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-22: skipped this run (fifth today)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-23: skipped this run
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-23: skipped this run (second today)
no open ideas, 3 improve branches still waiting for Josh, 3 pitches waiting. nothing to do.

## 2026-12-23: skipped this run (third today)
no open ideas, 3 improve branches still waiting for Josh, 3 pitches waiting. nothing to do.

## 2026-12-23: skipped this run (fourth today)
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-23: drop the market-level features (not shipped)
Idea from the list (approved pitch drop-market-features). Retrained the lgbm_blend without some of the market features (mkt_r_21, mkt_vol_21, vix_close, vix_chg_21), everything else the same: 300 trees, refit every 26 weeks, 5 bps per side, selection 2018-2023, fresh data pull. Scratch script, nothing committed. Gotcha: yfinance rate limited the index/VIX download on some pulls and the market columns came out all NaN, which makes the "with market features" model identical to the dropped one. I checked they are non-null before the holdout run, and the selection run had real market data (baseline IC 0.0253 is in line with earlier runs).

| config | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|
| baseline | 0.0253 | 0.55 | 12.7% | -40.8% | 0.65 |
| A: drop vix_close and vix_chg_21 | 0.0145 | 0.62 | 13.7% | -40.8% | 0.60 |
| B: drop all 4 market features | 0.0207 | 0.75 | 14.9% | -38.1% | 0.49 |

2 of 4 configs used. B beat the baseline on Sharpe, return, drawdown and turnover but IC went down, so I looked at the holdout once for B and the baseline: baseline +31.6%/yr, Sharpe 1.38, IC 0.0353, max DD -23.5%; B +13.7%/yr, Sharpe 0.68, IC 0.0126, max DD -19.7%. Much worse on the holdout, nothing adjusted after seeing it.

Verdict: ruled out, the selection win was a lower-IC, lower-turnover change that doesn't hold up, so the market features are earning their keep out of sample. No branch. up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3) anyway. Added one pitch (min-leaf-size). tree-count and column-sampling are still open.

## 2026-12-24: tree count (150 and 600 vs 300), no result
I tried to run baseline 300, 150 and 600 trees at the same time on a 4 core box. Each lightgbm fit uses all cores, so the three runs fought each other and none finished in 30 minutes. No numbers, nothing tried that counts against the 4 config limit, no holdout looked at, nothing shipped. Next time: run one config at a time (about 10 to 12 minutes each when alone), or cut n_jobs. Idea stays open in ideas.md.

## 2026-12-24: tree count, 150 and 600 vs 300 (not shipped)
Idea from the list (approved pitch tree-count). Ran the lgbm_blend walk-forward on 2018-2023 one config at a time this time (about 10 min each on 4 cores), only n_estimators changed in both models of the blend, learning rate 0.03, refit every 26 weeks, 5 bps per side, fresh data pull, market columns checked non-null. Scratch script, nothing committed.

| config | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|
| baseline 300 trees | 0.0233 | 0.65 | 15.9% | -40.8% | 0.65 |
| A: 150 trees | 0.0235 | 0.68 | 14.9% | -38.2% | 0.64 |
| B: 600 trees | 0.0195 | 0.62 | 16.3% | -46.9% | 0.66 |

3 of 4 configs used (counting the baseline as one rerun). 150 trees gave a small Sharpe and drawdown gain but IC is flat and return is lower, which is inside the noise I've seen between runs on this data (baseline Sharpe has moved 0.55 to 0.72 across pulls). 600 is worse on IC and drawdown, so more trees overfit. Holdout not looked at. Verdict: ruled out, no clear win, no branch. up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3) anyway. Added one pitch (reg-lambda). column-sampling is still open.

## 2026-12-24: column sampling 0.5 and 0.4 vs 0.7 (not shipped)
Idea from the list (approved pitch column-sampling). Ran the lgbm_blend walk-forward on 2018-2023 one config at a time, only colsample_bytree changed in both models of the blend (300 trees, refit every 26 weeks, 5 bps per side), fresh data pull, market columns checked non-null. Scratch script, nothing committed.

| config | sel IC | sel Sharpe | ann return | max DD | turnover |
|---|---|---|---|---|---|
| baseline 0.7 | 0.0230 | 0.65 | 16.1% | -40.5% | 0.64 |
| A: 0.5 | 0.0231 | 0.62 | 15.3% | -42.5% | 0.63 |
| B: 0.4 | 0.0214 | 0.62 | 14.8% | -40.9% | 0.63 |

3 of 4 configs used (baseline counted). Neither beat the baseline on Sharpe, return or drawdown, IC flat to lower. Holdout not looked at. Verdict: ruled out, no branch. Added one pitch (extra-trees). min-leaf-size is still open.

## 2026-12-25: minimum leaf size, 500 and 2000 vs 1000 (won, not pushed)
Idea from the list (approved pitch min-leaf-size). Ran the lgbm_blend walk-forward on 2018-2023 one config at a time, only min_child_samples changed in both models of the blend (300 trees, refit every 26 weeks, 5 bps per side), fresh data pull, market columns checked non-null. Scratch script.

| config | sel IC | sel Sharpe | ann return | max DD |
|---|---|---|---|---|
| baseline 1000 | 0.0225 | 0.59 | 14.1% | -41.0% |
| A: 500 | 0.0199 | 0.62 | 15.6% | -46.3% |
| B: 2000 | 0.0279 | 0.71 | 17.0% | -39.4% |

3 of 4 configs used (baseline counted). 2000 beat the baseline on IC, Sharpe, return and drawdown; 500 lost on IC and drawdown so I dropped it. Looked at the holdout once, for 1000 and 2000 only:

| holdout | IC | Sharpe | ann return | max DD |
|---|---|---|---|---|
| 1000 | 0.0329 | 1.32 | +29.2% | -19.9% |
| 2000 | 0.0302 | 1.37 | +31.6% | -22.5% |

Return and Sharpe went up, IC and drawdown a bit worse (small). Nothing adjusted after seeing it. Verdict: win, but I did not push a branch because up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). The change is one line (min_child_samples 1000 to 2000 in ranking.py) plus a small test, saved as notes/patches/min-leaf-size.patch to apply once a slot frees. 125 tests pass with it. It touches ranking.py so it would be held for Josh anyway. Added one pitch (min-leaf-size-3000).

## 2026-12-25: skipped this run
Nothing changed: no open ideas, no failed branches of mine, and up-day-share, seed-bagging and skew-feature are still waiting for Josh (cap of 3). Proposals already has 3 new. Nothing started.

## 2026-12-26: skipped this run
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. Nothing started.

## 2026-12-26: skipped this run (later)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. Nothing started.

## 2026-12-26: skipped this run (evening)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. Nothing started.

## 2026-12-27: skipped this run
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. Nothing started.

## 2026-12-27: skipped this run (later)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. Nothing started.

## 2026-12-27: skipped this run (midday)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. Nothing started.

## 2026-12-27: skipped this run (afternoon)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. Nothing started.

## 2026-12-27: skipped this run (evening)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win from 12-25 is still unpushed for the same reason. Nothing started.

## 2026-12-27: skipped this run (night)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-28: skipped this run
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-28: skipped this run (midday)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-28: skipped this run (afternoon)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-28: skipped this run (evening)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-28: skipped this run (night)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-29: skipped this run
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-29: skipped this run (midday)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-29: skipped this run (afternoon)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-29: skipped this run (evening)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-29: skipped this run (night)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-29: skipped this run (late night)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-30: skipped this run
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-30: skipped this run (later)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-30: skipped this run (midday)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-30: skipped this run (evening)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-30: skipped this run (night)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-31: skipped this run
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-31: skipped this run (midday)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-31: skipped this run (afternoon)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2026-12-31: skipped this run (evening)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2027-01-01: skipped this run
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2027-01-01: skipped this run (morning)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2027-01-01: skipped this run (midday)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2027-01-01: skipped this run (afternoon)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2027-01-01: skipped this run (evening)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2027-01-02: skipped this run
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2027-01-02: skipped this run (morning)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.

## 2027-01-02: skipped this run (midday)
Same as last run: no open ideas, no failed branches of mine, up-day-share, seed-bagging and skew-feature still waiting for Josh (cap of 3), proposals has 3 new. The min-leaf-size 2000 win is still unpushed for the same reason. Nothing started.
