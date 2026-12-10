# Ideas from Josh

These come first, before anything else. Take the oldest open one.

How to mark them:
- `- [ ]` open
- `- [~]` being worked on, add the branch name, like `(improve/due-countdown)`
- `- [x]` shipped, add the date
- `- [?]` stuck or needs Josh, add one line on why

Big ideas can ship in pieces: ship the first useful piece, then leave the rest open with a note.

## Open
- [x] Try sector momentum in the ranker: Add how each stock's sector did over the last 3 months as a feature and test it on 2018 to 2023 under the usual rules. (team pitch `sector-momentum`, approved 2026-12-05) (2026-12-06 run could not start: yfinance blocked by the sandbox proxy, 403, no price data) (2026-12-06: ruled out, no clear selection win, not shipped)
- [x] Only swap a stock when the new pick is clearly better: Keep a holding unless the replacement ranks well above it, to cut trades that cost fees for little gain. This changes the portfolio rule, so it would be held for your go. (team pitch `turnover-aware`, approved 2026-12-05) (2026-12-06: ruled out, swap margin cut turnover and won on 2018-2023 (Sharpe 0.63 to 0.77) but lost on the holdout (ann +32.2% to +28.1%), not shipped)
- [x] Add the pairwise ranker to the blend: Blend the lambdarank model's scores with the current regressor blend and test the mix on 2018 to 2023 under the usual rules, with fixed equal weights. (team pitch `lambdarank-blend`, approved 2026-12-06) (2026-12-07: ruled out, every mix lost on 2018-2023 (blend Sharpe 0.61 to 0.52), holdout not looked at, not shipped)
- [x] Add overnight gap features as an earnings proxy: Add the average overnight gap and the biggest gap over the last 21 and 63 days as ranked features, and test them on 2018 to 2023 under the usual rules. (team pitch `overnight-gap-features`, approved 2026-12-07) (2026-12-07: already tested in my 2026-12-06 notes, won on 2018-2023 (Sharpe 0.56 to 0.66) but lost on the holdout (+30.2% to +27.4%), holdout already used once so not rerun, not shipped)
- [x] Add beta-adjusted (residual) momentum as a feature: Add 12-1 and 6-1 momentum after removing each stock's market beta, ranked each week, and test on 2018 to 2023 under the usual rules. (team pitch `residual-momentum`, approved 2026-12-07) (2026-12-07: already tested in my 2026-12-06 notes, won on 2018-2023 (Sharpe 0.62 to 0.70) but lost on the holdout (+28.9% to +28.1%, Sharpe 1.32 to 1.30), holdout already used once so not rerun, not shipped)
- [x] Average the blend over several random seeds: Train the blend with 3 or 5 different random seeds each refit and average the week ranks, then test on 2018 to 2023 under the usual rules. (team pitch `seed-bagging`, approved 2026-12-07) (2026-12-07: shipped to improve/seed-bagging, 5 seeds, selection Sharpe 0.57 to 0.62, holdout +28.6% to +30.0%, waiting for Josh)
- [x] Try return skew and per-risk momentum on top of up-day share: After up-day share ships, retest 63-day return skew alone as the next feature, since it had the best selection Sharpe but flat IC. Compare against the new baseline on 2018 to 2023 only, with 2 configs. (team pitch `skew-feature`, approved 2026-12-08) (2026-12-08: shipped to improve/skew-feature, selection Sharpe 0.55 to 0.66, holdout +26.1% to +28.8%, built on up-day-share, waiting for Josh)
- [x] Test a 2 to 1 weighting of return and risk models: Weight the return-rank model and risk-adjusted model 2 to 1 (and 1 to 2) instead of equal, and test on 2018 to 2023 only with 2 configs. (team pitch `blend-weight-risk`, approved 2026-12-08) (2026-12-08: ruled out, 2 to 1 selection Sharpe 0.70 to 0.67, 1 to 2 to 0.61, holdout not looked at, not shipped)
- [x] Add distance from 252-day high as a feature: Add how far each stock is below its 252-day high and below its 63-day high, ranked each week, and test on 2018 to 2023 only with 2 configs. (team pitch `drawdown-feature`, approved 2026-12-08) (2026-12-08: ruled out, dist from 63-day high lost on 2018-2023 (Sharpe 0.63 to 0.56), adding the 6-month high too 0.60, holdout not looked at, not shipped)
- [x] Add volume-based features (illiquidity, volume trend): Add amihud illiquidity, 21 over 126 day volume trend and signed volume pressure as ranked features, one at a time, and test on 2018 to 2023 only with 3 configs. (team pitch `volume-features`, approved 2026-12-10) (2026-12-10: ruled out, none of 3 volume features beat baseline Sharpe 0.62 on 2018-2023 (0.60, 0.60, 0.60), holdout not looked at, not shipped)
- [ ] Drop the weakest features and retrain: Rank features by average gain over the selection-year refits, drop the bottom third, and compare against the full set on 2018 to 2023 only with 2 configs. (team pitch `prune-features`, approved 2026-12-10)
- [ ] Add average intraday (open to close) return: Add the mean open-to-close return over 21 and 63 days as ranked features, one at a time, and test on 2018 to 2023 only with 2 configs. (team pitch `intraday-return`, approved 2026-12-10)
