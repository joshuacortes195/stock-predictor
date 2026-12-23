# Stage 1: build the React frontend
FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# the saved top 20 gets built into the page, the import in the frontend is ../../models from src
COPY models/front_page.json /models/front_page.json
RUN npm run build

# Stage 2: Python serving image (Flask + models + built frontend)
FROM python:3.14-slim
WORKDIR /app
# lightgbm needs the openmp runtime
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements-serve.txt ./
RUN pip install --no-cache-dir -r requirements-serve.txt
COPY src/ src/
COPY api/ api/
COPY models/ models/
# the seed test results shown next to the ranking
COPY data/snapshots/ data/snapshots/
COPY --from=frontend /build/dist frontend/dist/

# Lambda Web Adapter: on AWS Lambda this extension turns function
# invocations into plain HTTP requests against the gunicorn server below.
# Outside Lambda (Render, local docker) the file is inert.
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:0.9.1 /lambda-adapter /opt/extensions/lambda-adapter

# Drop root: the app only needs read access to code and models, plus a
# writable data/ for the SQLite + keyfile fallback when DATABASE_URL or
# SECRET_KEY are unset.
RUN useradd --create-home appuser && mkdir -p data && chown appuser:appuser data
USER appuser

# PORT=8080 is the adapter's default; Render overrides PORT at runtime.
# WEB_CONCURRENCY: 1 on Lambda (one request per instance), 2 on Render.
# RANK_WARMUP: rank the s&p 500 in the background right after boot
ENV PYTHONUNBUFFERED=1 PORT=8080 RANK_WARMUP=1
CMD ["sh", "-c", "gunicorn --workers ${WEB_CONCURRENCY:-2} --threads 4 --timeout 120 --bind 0.0.0.0:${PORT} api.app:app"]
