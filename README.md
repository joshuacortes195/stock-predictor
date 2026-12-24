# Stock Movement Predictor

Every week a model ranks the S&P 500 by which stocks look most likely to beat the rest over the next week. The app opens on that week's top 20, says how the ranking has really done in testing, and lets you look up any ticker.

**[Open the app](https://stock-predictor-o9e2.onrender.com)** (it runs on a free server, so the first visit after a quiet spell can take about a minute)

![The front page: this week's top 20 next to the test results](docs/images/top-20.png)

## Does it beat the market?

Since 2024 it has in testing, but the lead is still small enough to be luck.

| Period | Top 20, after costs | SPY, same dates | Lead a year, 95% range |
|---|---|---|---|
| January 2024 to November 2026 | **+29.8%** a year (27.1 to 34.8) | +17.9% | -4.1 to +25.4 points |
| 2018 to 2023 | **+14.3%** a year (12.9 to 16.1) | +11.2% | -8.9 to +21.4 points |

Each return is the average of 10 runs with different random seeds, with the lowest and highest in brackets. The model is refit every 26 weeks on older data only. Where it falls short:

- The 95% range includes zero in both periods.
- 9 of the 10 runs lost to SPY in 2024, and all 10 did in 2018, 2022 and 2023.
- From 2018 to 2023 it was no better than SPY for the risk taken, with a worst drop of 43% against 32%.
- I've looked at 2024 on many times while testing ideas, so it isn't a clean test anymore. A paper trading bot (no real money) is the real test now.

Not investment advice. The full method, every result and what didn't work are in [docs/ranker.md](docs/ranker.md).

## How it works

- **Data:** daily prices from Yahoo Finance since 2013. A stock only counts for the weeks it was really in the S&P 500, and the ones that later left are included when their prices still exist.
- **Model:** a LightGBM blend on 27 features per stock, trained to rank next week's returns from one Monday's open to the next.
- **Checks:** tests make sure no feature can see the future, and a new model only replaces the live one if it ranks 13 unseen weeks better or the live one has gotten old.
- **App:** a Flask API and a React front end in one Docker image. The top 20 is saved every Saturday and ships inside the page, then the server swaps in newer prices once it has ranked everything.

The app also still shows my first model, which guesses up or down for a single stock. It never beat always guessing "up", and [docs/direction-model.md](docs/direction-model.md) explains why.

## Run it

You need Python 3.13 or 3.14 and Node 22. On macOS LightGBM also needs `brew install libomp`.

```bash
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
python api/app.py        # http://127.0.0.1:5001, trained models are included
```

Run the tests with `pytest tests/ -q`, and `npm test` in `frontend/`. To retrain the ranker, run `python scripts/download_data.py` and then `python scripts/train_ranker.py`.

## More

- [docs/ranker.md](docs/ranker.md): the weekly ranker, the full method, results and limits
- [docs/direction-model.md](docs/direction-model.md): the first up or down model and what it taught me
- [docs/deploy.md](docs/deploy.md): running the API and front end in development, accounts, and deploying to Render or AWS
