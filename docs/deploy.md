# Running and deploying the app

Set up Python first, see [Setup](direction-model.md#setup).

## Run the API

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

## Run the frontend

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
