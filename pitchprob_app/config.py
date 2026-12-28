import os
from datetime import date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
# PITCHPROB_DATA_DIR lets deployments point the SQLite store at a persistent
# disk mount (e.g. Render disks) instead of the in-tree data/ directory.
DATA_DIR = Path(os.environ.get("PITCHPROB_DATA_DIR", str(BASE_DIR / "data")))
MODELS_DIR = BASE_DIR / "models"
DB_PATH = DATA_DIR / "pitchprob.db"
ALIASES_PATH = DATA_DIR / "team_aliases.csv"


def _load_dotenv():
    """Read KEY=VALUE lines from a file called .env (if it exists) into os.environ."""
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()

# key = our short code (also the football-data.org competition code)
# fd_code = football-data.org competition code, pb_name = penaltyblog / football-data.co.uk name
# espn_slug = ESPN site-API soccer slug (evidence provider); None = not covered
LEAGUES = {
    "PL": {"name": "Premier League", "country": "England", "fd_code": "PL", "pb_name": "ENG Premier League",
           "espn_slug": "eng.1",
           "emblem_url": "https://crests.football-data.org/PL.png", "kind": "club"},
    "PD": {"name": "La Liga", "country": "Spain", "fd_code": "PD", "pb_name": "ESP La Liga",
           "espn_slug": "esp.1",
           "emblem_url": "https://crests.football-data.org/PD.png", "kind": "club"},
    "SA": {"name": "Serie A", "country": "Italy", "fd_code": "SA", "pb_name": "ITA Serie A",
           "espn_slug": "ita.1",
           "emblem_url": "https://crests.football-data.org/SA.png", "kind": "club"},
    "BL1": {"name": "Bundesliga", "country": "Germany", "fd_code": "BL1", "pb_name": "DEU Bundesliga 1",
            "espn_slug": "ger.1",
            "emblem_url": "https://crests.football-data.org/BL1.png", "kind": "club"},
    "FL1": {"name": "Ligue 1", "country": "France", "fd_code": "FL1", "pb_name": "FRA Ligue 1",
            "espn_slug": "fra.1",
            "emblem_url": "https://crests.football-data.org/FL1.png", "kind": "club"},
    "CL": {"name": "Champions League", "country": "Europe", "fd_code": "CL", "pb_name": None,
           "espn_slug": None,
           "emblem_url": "https://crests.football-data.org/CL.png", "kind": "club"},
    "UNL": {"name": "UEFA Nations League", "country": "Europe", "fd_code": "UNL", "pb_name": None,
            "espn_slug": None,
            "emblem_url": None, "kind": "national"},
}

FOOTBALL_DATA_TOKEN = os.environ.get("FOOTBALL_DATA_TOKEN", "")
FD_BASE_URL = "https://api.football-data.org/v4"
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "google/gemini-2.5-flash")
OPENROUTER_API_BASE_URL = os.environ.get("OPENROUTER_API_BASE_URL", "https://openrouter.ai/api/v1")
OPENROUTER_DAILY_REQUEST_LIMIT = int(os.environ.get("OPENROUTER_DAILY_REQUEST_LIMIT", "22"))
OPENROUTER_MONTHLY_SPEND_LIMIT_USD = float(os.environ.get("OPENROUTER_MONTHLY_SPEND_LIMIT_USD", "5"))
OPENROUTER_REQUEST_TIMEOUT_SECONDS = float(os.environ.get("OPENROUTER_REQUEST_TIMEOUT_SECONDS", "60"))
# Only fixtures kicking off within this many hours are sent to the AI batch; farther-out
# fixtures would be re-billed again at their next forecast cutoff anyway.
AI_BATCH_KICKOFF_WINDOW_HOURS = int(os.environ.get("AI_BATCH_KICKOFF_WINDOW_HOURS", "48"))
SPORTMONKS_API_KEY = os.environ.get("SPORTMONKS_API_KEY", "")
SPORTMONKS_API_TOKEN = os.environ.get("SPORTMONKS_API_TOKEN", "")
# Which evidence provider feeds lineup/injury context to the AI analysis:
# "espn" (free, keyless) or "sportmonks" (paid). See scheduler.run_lineup_refresh.
EVIDENCE_PROVIDER = os.environ.get("EVIDENCE_PROVIDER", "espn").strip().lower()
SPORTMONKS_API_BASE_URL = os.environ.get(
    "SPORTMONKS_API_BASE_URL",
    "https://api.sportmonks.com/v3/football",
)

# ── Scheduler (design section 10.3) ───────────────────────────────────────────
SCHEDULER_TICK_MINUTES = int(os.environ.get("SCHEDULER_TICK_MINUTES", "30"))
SCHEDULER_AI_BATCH_MINUTES = int(os.environ.get("SCHEDULER_AI_BATCH_MINUTES", "60"))
SCHEDULER_LINEUP_MINUTES = int(os.environ.get("SCHEDULER_LINEUP_MINUTES", "720"))
SCHEDULER_CHALLENGER_MINUTES = int(os.environ.get("SCHEDULER_CHALLENGER_MINUTES", "1440"))
SCHEDULER_MONITORING_MINUTES = int(os.environ.get("SCHEDULER_MONITORING_MINUTES", str(7 * 24 * 60)))

XI = 0.0019           # time-decay rate in Dixon-Coles weighting; emphasises recent results
TRAIN_WINDOW_DAYS = 1095
SEASONS_BACK = 3      # how many completed seasons to train on (plus the current one)
FIXTURE_DAYS_AHEAD = 7
LOCK_MINUTES = 60     # forecasts are frozen this many minutes before kickoff (tamper-proof)

# ── Step feature flags ─────────────────────────────────────────────────────────
# All start False. Set to True only after `python cli.py compare` says "adopt".
USE_ELO_BLEND = True         # Step 2: validated Dixon-Coles/Elo blend (club leagues only)
USE_PLATT = False            # Step 3: Platt recalibration for Over/Under and BTTS
USE_NB_CORNERS = False       # Step 5: negative-binomial corner model instead of Poisson
ELO_BLEND_WEIGHT = 0.5      # Step 2: weight for Elo in the blend (0.35 and 0.5 tested; both adopted)
USE_MULTICLASS_CALIBRATION = False
USE_NO_PICK = True


def season_label(d: date) -> str:
    """European seasons start in July/August: 2026-10-28 -> '2026-2027'."""
    start = d.year if d.month >= 7 else d.year - 1
    return f"{start}-{start + 1}"


def seasons_to_load(today: date | None = None) -> list[str]:
    today = today or date.today()
    start = int(season_label(today)[:4])
    return [f"{y}-{y + 1}" for y in range(start - SEASONS_BACK, start + 1)]