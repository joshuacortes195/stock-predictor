# Stock Movement Predictor

Two models live in this repo:

- **v2, the weekly ranker (current).** Every week it ranks all ~500 S&P 500 stocks by how likely each one is to beat the others over the next week. A paper trading bot in my personal dashboard holds the top 20 and rebalances every Friday night. It retrains itself every Saturday on data up to that day.
- **v1, the direction classifier (July 2026).** Picks one ticker and predicts up or down over the next day, week or month. It never beat a "always guess up" baseline, which is written up honestly below. The web app still shows it under the v2 rank.

## v2: the weekly ranker

### Why v1 wasn't enough

v1 asked "will this one stock go up?" and the honest answer was no better than a coin flip (1 week model: 53.1% accuracy vs a 53.4% baseline, ROC-AUC 0.521). It was also frozen: the download script had a hard coded end date of 2026-06-30, so even a retrain would have learned from the same old window.

v2 changes the question to "which stocks will do better than the others next week?" That's the question a portfolio actually needs answered, and it's one where small, real signals add up across 500 stocks.

### How it works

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
- **Former members.** 295 stocks left the index since 2013. Yahoo still has prices for 119 of them (the ones that dropped out but kept trading). Some of those are a different company reusing an old symbol (its prices start long after the old company joined), and some have too little history or no sector on Yahoo. Dropping those leaves 102 in the data. Companies that were bought out or went bankrupt are gone from Yahoo, so the fix is partial.

### Portfolio rules (backtest and paper bot use the same code)

`select_portfolio` holds the top 20 at an equal share each, allows at most 8 from one sector (40%), and keeps a held stock as long as it's still in the top 40 so it doesn't trade on tiny rank changes. The paper bot also skips buying a stock that reports earnings in the coming week. The backtest charges 5 basis points per side on every trade.

### Results

Walk-forward: the model is refit every 26 weeks using only older data. The model family was picked on the **selection years (2018 to 2023)** by after-cost Sharpe ratio. The **holdout (2024 to Nov 2026)** played no part in choosing anything. These numbers include the 102 former members (see above).

| Period | Strategy | Annual return | Volatility | Sharpe | Worst drop |
|---|---|---|---|---|---|
| 2018 to 2023 | **Top 20, after costs** | **+18.2%** | 29.3% | **0.71** | -42.5% |
| 2018 to 2023 | Equal weight S&P 500 | +10.2% | 21.0% | 0.57 | -38.0% |
| 2018 to 2023 | SPY | +11.2% | 18.8% | 0.66 | -31.8% |
| 2024 to 2026 | **Top 20, after costs** | **+28.9%** | 20.5% | **1.34** | -20.4% |
| 2024 to 2026 | Equal weight S&P 500 | +14.1% | 14.0% | 1.01 | -17.5% |
| 2024 to 2026 | SPY | +17.9% | 16.2% | 1.10 | -19.7% |

Ranking skill (information coefficient, the weekly rank correlation between the score and what actually happened): **0.027 in the selection years (t = 2.26) and 0.034 in the holdout (t = 2.69)**. Small, but positive in both periods.

Adding the former members made every number more honest. Before, with only today's members, the top 20 showed +21.6% (2018 to 2023) and +33.8% (2024 to 2026), and the equal weight S&P showed +12.4% and +16.0%. The drop in the equal weight benchmark is the survivorship bias that got taken out.

Every candidate on the holdout (selection-year Sharpe in brackets, which is what the choice was based on):

| Candidate | Holdout IC | Holdout annual return | Holdout Sharpe |
|---|---|---|---|
| **LightGBM blend (selected, 0.71)** | 0.034 | +28.9% | 1.34 |
| LightGBM regressor (0.57) | 0.035 | +30.7% | 1.13 |
| Short-term reversal, one feature (0.58) | 0.012 | +8.3% | 0.45 |
| LightGBM LambdaRank (0.56) | 0.011 | +11.5% | 0.49 |
| Low volatility, one feature (0.70) | -0.010 | +12.3% | 1.08 |
| Ridge regression (0.41) | 0.025 | +10.9% | 0.54 |
| 12-1 momentum, one feature (0.35) | 0.029 | +26.0% | 0.89 |

The blend was added after the first run showed the plain regressor's returns came with much bigger drops (-47.6% in 2020). Training a second model on volatility-adjusted return and averaging the two rankings raised the selection-year Sharpe and cut the worst drop. That choice was made on the selection years only.

**Training on every trading day didn't work.** To let the model learn something new every single night, I tried one training row per stock per trading day (each labeled with the next 5 trading days) instead of one per week. Same model, same weekly backtest: the holdout fell from +28.9% to +11.6% a year (IC 0.034 to 0.008), and 5x stronger regularization only got +10.3%. So the model learns from whole weeks, the same unit it trades. The option is still there (`train_ranker.py --every-day`) and is tested.

Full numbers: `models/ranker_metrics.json`. Weekly holdout growth of $1 for the model, SPY and the equal weight S&P: `models/ranker_holdout_curve.csv`.

### Weekly retraining with a fair promotion check

`scripts/retrain_weekly.py` runs every Saturday from my dashboard's GitHub Action. It downloads prices up to that day and trains a challenger on everything **except the last 13 weeks**. Then it scores the challenger and the live model's twin (trained the same way) on those 13 weeks, which neither has seen. The challenger only replaces the live model if it ranks those weeks better, or if the live model is over half a year old. The version that actually trades is then refit on all data up to now.

### Never behind

- **Every weeknight** the paper bot's job runs `scripts/refit_nightly.py` before ranking. The night a new week's result comes in (at the Monday open that ends that week of holding), the live model is refit on everything known, days before the Saturday check. Quiet nights are skipped. A refit whose ranking of that night's stocks barely agrees with the current model (rank correlation under 0.5) is thrown away as a bad data night. Rankings themselves use fresh prices every night.
- **Every month** `.github/workflows/refresh-models.yml` in this repo downloads fresh data, retrains the v1 up/down models, runs the same promotion check on the ranker this app serves, and commits the models so Render redeploys with them.

### Limits

- **Survivorship bias, partly fixed.** Former members that kept trading are in the data for the years they were in the index. Ones that were bought out or went bankrupt aren't, because Yahoo dropped their prices. That still flatters every strategy in the tables a little, including the equal weight benchmark, which is why the model is compared against that benchmark and not just SPY.
- **More risk than SPY.** The top 20 is more volatile than the index (21% to 29% a year vs 16% to 19%) and fell further in 2020 (-42% vs -32%).
- **The holdout is one market.** 2024 to 2026 was a strong period for stocks. Three years can't show how it does in a long bear market.
- **Paper trading first.** The plan is 3 months of live paper trading on Alpaca, judged against SPY over the same days, before trusting it with real money.
- **Not financial advice.** This is a personal project.

### Run it

```bash
pip install -r requirements.txt     # on macOS LightGBM also needs: brew install libomp
python scripts/download_data.py     # about a minute, prices up to today
python scripts/train_ranker.py      # about 6 minutes on 8 cores, writes models/ranker*.joblib and metrics
pytest tests/ -q
```

The API serves the ranking at `GET /api/rank?ticker=AAPL` (or with no ticker, the top 20). It ranks the whole S&P 500 in the background after boot and refreshes every 6 hours.

---

## v1: the direction classifier (July 2026)


A full-stack app where a user picks a stock ticker and gets a model-driven
prediction of its **direction** (up/down) over the next day, week, or month —
not a price forecast. Users can register and keep a persistent watchlist.
Built as a portfolio project to demonstrate defensible ML methodology end to
end: data → model → API → frontend.

## Architecture

Four layers:

1. **Model** — scikit-learn classifier trained on engineered technical
   features (returns, momentum, volatility, RSI, volume ratio) plus
   market-context features (S&P 500 index returns, VIX level/change,
   excess return over the index, day-of-week), evaluated with a
   chronological holdout and time-aware CV against naive baselines.
2. **API** — Flask service (`api/app.py`) that loads the trained per-horizon
   models and, given any ticker, fetches recent data live and returns a
   direction prediction + confidence + per-feature explanation.
3. **Accounts & watchlist** (`api/accounts.py`) — SQLite-backed users and
   per-user watchlists. Passwords are scrypt-hashed (Werkzeug); login state
   is a signed HttpOnly SameSite=Lax session cookie; every query is
   parameterized; auth endpoints are rate-limited; mutating endpoints
   require a JSON body (CSRF belt-and-braces on top of SameSite).
4. **Frontend** — React + TypeScript + Vite + Tailwind UI: ticker search
   with an accessible combobox, price chart, prediction cards, login/signup,
   and an infinite-scroll watchlist page.

## Why direction, not price

Raw stock price levels are dominated by autocorrelation — a model that just
echoes yesterday's price looks deceptively accurate. The EDA notebook
(`notebooks/01_eda.ipynb`) confirms this directly: daily closing price has
~0.999 lag-1 autocorrelation (trivial but useless), while daily *returns*
are close to zero autocorrelation. So this project predicts **next-day
direction** instead, uses a **chronological** train/test split (never
shuffled), and constrains every feature to only use information available
at or before the prediction time (no lookahead leakage — enforced by
`tests/test_features.py`). Every model is compared against naive baselines
(majority class, "same direction as yesterday") — see [Results](#results).

## Data

The original plan was to train on Kaggle's `camnugent/sandp500` dataset, but
no Kaggle API credentials were available. Instead, training data comes
directly from **[`yfinance`](https://pypi.org/project/yfinance/)**: daily
OHLCV for 499 of the 503 current S&P 500 constituents (4 recent additions
had too little history), 2016-01 to 2026-06, pooled across tickers so the
model learns generalizable patterns rather than one stock's quirks. No API
credentials needed, and the same library is reused for live serving.

Two auxiliary datasets add market context, also via `yfinance` so the same
features are computable live at serving time: the **S&P 500 index** (`^GSPC`
— market return, market volatility, and each stock's excess return over the
market) and the **CBOE Volatility Index** (`^VIX` — the market's forward
volatility expectation, level and 5-day change). Both join the stock panel
by date using only information available at or before each row's close.

For serving, the API fetches ~9 months of recent OHLCV live via `yfinance`
for whatever ticker the user requests, so predictions work for **any**
ticker — including ones outside the S&P 500 training set. Verified working
for `QSI` (Quantum-Si — a small-cap, not in the S&P 500) and `QCOM`
(Qualcomm — in the S&P 500). **Caveat:** since evaluation data only covers
S&P 500 names, accuracy on tickers well outside that distribution (like
QSI) is unverified — the API surfaces this caveat in every response.

## Repo structure

```
stock-predictor/
├── data/                       # raw/processed data + app.db + secret key (all gitignored)
├── notebooks/
│   ├── 01_eda.ipynb            # data exploration, autocorrelation, class balance
│   └── 02_modeling.ipynb       # baselines, CV, final holdout evaluation
├── scripts/
│   ├── download_data.py        # fetches the S&P 500 panel via yfinance
│   ├── build_features.py       # builds the engineered feature panel
│   └── train_model.py          # CV model selection + single holdout evaluation
├── src/stock_predictor/        # data.py, features.py, model.py (reusable pipeline code)
├── models/                     # direction_model.joblib + metrics.json (committed — small, lets the API run without retraining)
├── tests/                      # leakage / feature-correctness / auth+watchlist tests (pytest)
├── api/
│   ├── app.py                  # Flask serving layer (predictions, metrics, tickers)
│   └── accounts.py             # users + watchlist: SQLite, scrypt hashing, sessions
└── frontend/                   # React + TS + Vite + Tailwind UI
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# pip install -r requirements-dev.txt   # only for the notebooks (jupyterlab, matplotlib, seaborn)

python scripts/download_data.py     # ~30s, fetches data/raw/sp500_panel.csv via yfinance
python scripts/train_model.py       # features + CV model selection + holdout eval, saves models/
pytest tests/ -q                    # leakage / correctness checks
```

`scripts/train_model.py` is the canonical training path (it regenerates
`models/direction_model_{1d,1w,1m}.joblib` and `models/metrics.json`); the
notebooks document the original EDA and Phase 3 modeling walkthrough.

### Run the API

```bash
python api/app.py    # http://127.0.0.1:5001, GET /api/predict?ticker=AAPL
```

The serving layer is hardened for a local demo: it binds to localhost with
the Werkzeug debugger off (opt back in with `FLASK_DEBUG=1`), validates the
ticker against a strict Yahoo-symbol pattern before any upstream fetch,
restricts CORS to the Vite dev origin (override with `CORS_ORIGINS`),
rate-limits per IP, and returns generic errors instead of tracebacks.
Dependencies are pinned in `requirements.txt` (notebook extras in
`requirements-dev.txt`) and audited with `pip-audit`.

Accounts live in `data/app.db` (SQLite, created on first run alongside a
0600 session-signing key at `data/.secret_key`; both gitignored), or in
Postgres when `DATABASE_URL` is set — see [Deployment](#deployment). Set
`SECRET_KEY` to override the key file and `COOKIE_SECURE=1` when serving
over TLS. Auth endpoints: `POST /api/auth/register|login|logout`,
`GET /api/auth/me`; watchlist: `GET/POST /api/watchlist`,
`DELETE /api/watchlist/<symbol>`, `GET /api/watchlist/symbols` —
all watchlist routes require a logged-in session and are scoped to it.

### Run the frontend

```bash
cd frontend
npm install
npm run dev           # http://localhost:5173, proxies /api to the Flask server
```

## Deployment

One multi-stage `Dockerfile` serves every target: Node builds the React
app, then a single gunicorn process serves both the API and the static
frontend — same origin, so no CORS or cookie complications. Accounts live
in a free [Neon](https://neon.tech) Postgres database (serverless/free-tier
disks are ephemeral, so SQLite can't persist there); the app picks Postgres
whenever `DATABASE_URL` is set and falls back to SQLite otherwise. Cloud
schema is created automatically on first boot.

### AWS Lambda (primary — free indefinitely)

The image embeds the [AWS Lambda Web
Adapter](https://github.com/awslabs/aws-lambda-web-adapter), so the same
container runs as a Lambda function behind a public Function URL. Lambda's
always-free tier (1M requests + 400k GB-seconds/month) covers demo traffic
forever; the only real cost is ~$0.10/month of ECR image storage. Cold
starts are a few seconds after idle periods.

```bash
# prereqs: Docker running, AWS CLI v2 (`aws configure`), Neon DATABASE_URL
DATABASE_URL='postgresql://…' ./scripts/deploy_aws.sh
```

The script is idempotent: it creates the ECR repo, IAM role, function, and
Function URL on first run, and just pushes the new image on later runs
(reusing the deployed `SECRET_KEY` so sessions survive redeploys). It
prints the public app URL when done.

### Render (alternative — no credit card)

`render.yaml` is a Render Blueprint for the same image: New → Blueprint →
point Render at this repo, paste the Neon `DATABASE_URL` when prompted.
Free-tier caveat: the service spins down after ~15 idle minutes and takes
~1 minute to wake.

### Configuration knobs

All via env vars: `DATABASE_URL` (Postgres; unset = SQLite), `SECRET_KEY`,
`COOKIE_SECURE=1` (HTTPS-only cookies), `TRUST_PROXY=1` (honor
`X-Forwarded-For` from exactly one proxy hop so per-IP rate limiting sees
real client IPs), `WEB_CONCURRENCY` (gunicorn workers: 1 on Lambda, 2 on
Render), `CORS_ORIGINS` (only needed if the frontend is served from a
different origin).

## Results

The app serves three horizons (next day / week / month), each with its own
model selected by expanding-window CV and evaluated once on the chronological
holdout:

| Horizon | Majority baseline | Selected model | CV accuracy | Test accuracy | Test ROC-AUC |
|---|---|---|---|---|---|
| Next day (1d) | 0.520 | Logistic regression | 0.519 | 0.520 | 0.507 |
| Next week (1w) | 0.534 | Random forest | 0.549 | 0.531 | 0.521 |
| Next month (1m) | 0.554 | Random forest | 0.576 | 0.553 | 0.516 |

**No horizon beats its majority-class baseline on the holdout.** The longer
horizons carry marginally more rankable signal (ROC-AUC above 0.5) but the
headline is unchanged: predictions cluster near coin-flip, and the UI says so.
Note the baselines themselves rise with horizon — over a month most stocks
drift up, so "always predict up" gets harder to beat, not easier.

Next-day detail (the horizon studied most thoroughly):

Chronological holdout: trained on 2016-02 to 2024-05 (~1.01M rows), evaluated
once on 2024-05 to 2026-06 (~261k rows, never touched during training or CV).
The served model is selected by expanding-window CV on the training period
(date-based folds — see the leakage note below), then evaluated once on the
holdout.

| Model | CV accuracy (selection) | Test accuracy | Test ROC-AUC |
|---|---|---|---|
| Majority-class baseline | — | 0.520 | — |
| Persistence baseline ("same as yesterday") | — | 0.491 | — |
| Logistic regression *(selected & served)* | 0.519 | 0.520 | 0.507 |
| Random forest (depth-capped) | 0.519 | 0.521 | 0.521 |
| Hist. gradient boosting | 0.513 | 0.503 | 0.500 |

**No model meaningfully beats the naive majority-class baseline**, even after
adding market-context features (index returns, VIX, excess returns,
day-of-week). The market features did lift the random forest's ROC-AUC from
0.510 to 0.521 — a real but tiny amount of signal, nowhere near tradable.
Full metrics: `models/metrics.json`.

### A leakage bug worth documenting

The first CV run with market features showed gradient boosting at **65.7%
CV accuracy** — which promptly collapsed to 50.8% on the holdout. The cause:
`TimeSeriesSplit` on a multi-ticker panel sorted by *(ticker, date)* splits
by row position, not by date, so folds validated on calendar dates the model
had already seen through other tickers' rows. Date-synchronized features
(market return, VIX) act as a *date fingerprint*, letting a flexible model
memorize each date's market direction instead of learning anything
generalizable. The fix — folds defined on unique dates, so every validation
date is strictly after every training date — is enforced by a regression
test (`tests/test_model.py`). CV numbers above are from the fixed splitter;
the ~52% they show is the honest number.

## Limitations

- **The model does not predict market direction better than chance**, given
  only daily OHLCV-derived technical features. This is consistent with the
  near-zero return autocorrelation observed in the EDA and with the
  efficient-market-hypothesis expectation — not a bug to be tuned away.
- High recall (~0.95-0.97) in the results table is an artifact of both
  models leaning toward predicting "up" (the pooled class balance is itself
  slightly up-skewed, ~52%), not genuine predictive skill — precision stays
  near the base rate.
- Training data covers S&P 500 constituents only; accuracy on very different
  tickers (illiquid small-caps, newly-listed names, etc.) is unverified,
  even though the API will happily return a prediction for any ticker.
- **This is an educational demo, not investment advice**, and should not be
  used to make real trading decisions.
