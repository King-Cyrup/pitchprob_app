# PitchProb

Football match probability forecasting — trains Dixon-Coles statistical models on
historical results and shows Home / Draw / Away, Over 2.5, and Both Teams to Score
probabilities for upcoming matches from Europe's top five leagues and the Champions League.

The dashboard frontend is built with Next.js and TypeScript in `web/`. It reads the
existing SQLite-backed [FastAPI](https://fastapi.tiangolo.com) service; the legacy
[Streamlit](https://streamlit.io) dashboard remains available. Forecasts are produced
with [penaltyblog](https://penaltyblog.readthedocs.io).

## Quick start

```bash
# 1. Install
pip install -r requirements.txt

# 2. Add your football-data.org API token to .env
echo 'FOOTBALL_DATA_TOKEN=your-token' > .env          # Linux / Mac / WSL
# or:  Set-Content .env 'FOOTBALL_DATA_TOKEN=your-token'   (PowerShell)

# 3. Initialize the database
python cli.py init-db

# 4. Check your token can read the configured leagues
python cli.py check-access

# 5. Run the full pipeline (one-time bare-metal test)
python cli.py daily

# 6. Start the web server
uvicorn app:app --port 8080
```

Open http://127.0.0.1:8080 in a browser.

## Run the Next.js dashboard

Start the API from `pitchprob_app/` in one terminal:

```bash
uvicorn app:app --port 8080
```

In another terminal:

```bash
cd web
npm ci
```

Copy `web/.env.example` to `web/.env.local` and set `API_BASE_URL` to the FastAPI
address. If the API uses `APP_USERNAME` and `APP_PASSWORD`, set matching `API_USER`
and `API_PASSWORD` values in `.env.local`. Then run:

```bash
npm run dev
```

Open http://localhost:3000. The Next.js server makes all API requests; credentials
are not sent to the browser. `npm run build` creates the production build and
`npm start` serves it. The API also supports match results and live forecast insights.
The sidebar’s **This week** view shows the current weekly slate from stored forecasts.
Walk-forward backtest forecasts and corner probabilities are not persisted by the
current model pipeline. The weekly Streamlit view reuses scoreline probabilities
already stored with live forecasts.

## Deploy on Streamlit Community Cloud

The Streamlit entry point is `pitchprob_app/streamlit_app.py`. It renders the same
`templates/index.html` page as the local FastAPI app, so shared layout, styles, and
fixture interactions stay in sync. Edit that template to style both versions.
Its sidebar includes **This week**, which ranks up to 13 result forecasts from the
Premier League, La Liga, Serie A, and Bundesliga and shows up to four likely
scorelines using forecasts already stored in the database.

In Streamlit Community Cloud, create an app from this GitHub repository, select the
`pitch` branch, and set the main file path to `pitchprob_app/streamlit_app.py`. The
dependency file is beside the app entry point. The dashboard reads the committed
database and does not need API credentials at runtime.

### Daily data and model refresh

The GitHub Actions workflow at `.github/workflows/daily-model-refresh.yml` refreshes
results and fixtures, retrains the available league models, updates forecasts, grades
completed predictions, and commits the updated database and model artifacts to
`pitch`. Streamlit Community Cloud then redeploys from that commit.
The fixture sync also refreshes crest URLs for all teams in each competition, so
existing local databases can be backfilled by running `python cli.py sync-fixtures`.

Before enabling the workflow:

1. Revoke any football-data.org token that may have been committed in the past, then
   create a replacement. Never commit `.env` or paste a token into source code.
2. In GitHub, add the replacement as a repository Actions secret named
   `FOOTBALL_DATA_TOKEN` under **Settings → Secrets and variables → Actions**.
3. Ensure GitHub Actions is enabled and allowed to write repository contents. The
   workflow needs that permission to commit refreshed artifacts.
4. Confirm `pitch` is the repository's default branch. GitHub scheduled workflows run
   from the default branch. You can also start a refresh manually from the workflow's
   **Run workflow** button.

The workflow runs daily at 03:23 UTC. Failed result downloads or transient fixture API
errors fail the job instead of publishing stale model/database artifacts. The
domestic league models are retrained from the refreshed results; the Champions League
uses its bundled model because no Champions League historical-results source is
configured. The Streamlit app is public unless you restrict access in its Community
Cloud settings.

## CLI pipeline

Every command below works standalone. `daily` chains them.

```
load-history     Download finished matches from football-data.co.uk
sync-fixtures    Fetch upcoming fixtures from football-data.org
train            Train one Dixon-Coles model per league
predict          Write probabilities for upcoming fixtures
grade            Score old predictions against actual results

init-db          Create database tables
check-access     Verify your football-data.org API token
check-names      Find team names that need manual aliases
evaluate         Walk-forward backtest on the previous season
report [LEAGUE]  Print a results report with calibration bands
status           Show table counts
tracker          Print tracker snapshots, calibration bands, and pattern summaries
teams <CODE>     List the team names the model knows for a league
daily            Run the full pipeline end-to-end
```

The Champions League uses its bundled model (`models/CL.pkl`) for forecasts; its
upcoming fixtures are fetched from football-data.org. Domestic historical results
continue to be loaded from football-data.co.uk.

### Editing the league list

Edit `LEAGUES` in `config.py`. Each entry maps a short code to:
- `name` — display name
- `fd_code` — football-data.org competition code
- `pb_name` — football-data.co.uk / penaltyblog competition name
- `emblem_url` — the competition logo shown in the dashboard

## Database

A single SQLite file at `data/pitchprob.db`. Key tables:

| Table       | Purpose                                             |
|-------------|-----------------------------------------------------|
| `matches`   | Finished results — the training data               |
| `fixtures`  | Upcoming matches from the API                       |
| `predictions` | Per-fixture probabilities from the model         |
| `grades`    | Scored predictions (log loss + RPS vs baseline)     |
| `forecast_snapshots` | Immutable probability snapshots for later grading |
| `result_revisions` | Audit trail for corrected match results |

## Tests

```bash
python -m pytest -q           # all tests (synthetic data, no live API calls)
python -m pytest tests/test_pipeline.py::test_metrics -q  # single test
```

## Optional: password-protect the page

Set in `.env`:

```
APPP_PASSWORD=choose-a-long-password
APPP_USERNAME=pitchprob     # default; change if you like
```

Restart the server after editing `.env`. The browser will ask for username + password.
Unset `APP_PASSWORD` (or remove the line) to leave the page open.

## Data sources

- **Historical results** from [football-data.co.uk](https://www.football-data.co.uk/) via the
  `penaltyblog` library.
- **Upcoming fixtures** from the [football-data.org](https://www.football-data.org/) free API.

## Deployment

The design target is a Next.js frontend on Vercel and the FastAPI backend on Render:

- `render.yaml` (repo root) defines the backend service: uvicorn with a persistent
  disk (`PITCHPROB_DATA_DIR=/var/data`) for SQLite, and `SCHEDULER_IN_PROCESS=1` so
  the background scheduler (data pipeline, lineup refresh, AI batch, challenger
  evaluation, monitoring) runs inside the API process. Set the secret env vars
  (`FOOTBALL_DATA_TOKEN`, `OPENROUTER_API_KEY`, `SPORTMONKS_API_KEY`, `APP_PASSWORD`) in
  the Render dashboard — never commit them.
- The frontend (`web/`) deploys to Vercel; copy `web/.env.example` to configure
  `API_BASE_URL` and the API credentials.
- Without Render, run the scheduler separately with cron: `python cli.py scheduler --once`.

## Disclaimer

Probabilities are estimates from a statistical model — not betting advice. 18+ only.