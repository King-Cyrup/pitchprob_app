"""Streamlit dashboard, styled to match the PitchProb web application."""
import html
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from app import (  # noqa: E402
    _team_initials,
    api_dates,
    api_fixtures,
    api_insights,
    api_match,
    api_matches,
    api_result_days,
    api_results,
    api_team_matches,
)
from config import LEAGUES  # noqa: E402
from db import DB_PATH, connect  # noqa: E402
from weekly_slate import weekly_slate_data  # noqa: E402


st.set_page_config(
    page_title="PitchProb",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)

OUTCOME_NAMES = {"H": "Home", "D": "Draw", "A": "Away"}
VERDICTS = {
    "retain": (
        "No change",
        "The review found no verified evidence to change the model's forecast.",
    ),
    "review": (
        "Flagged for review",
        "The review flagged points worth checking. The decision engine kept the model's probabilities.",
    ),
    "propose_adjustment": (
        "Adjustment proposed",
        "The review proposed an adjustment. The decision engine only accepts changes within its validated limits.",
    ),
}
DETAIL_TABS = ("Overview", "Goals", "Correct score", "Corners", "Form & H2H", "Team matches", "AI analysis")


@st.cache_data(ttl=300, show_spinner="Loading fixtures and forecasts...")
def load_dashboard(day: str) -> dict:
    return api_matches(day)


@st.cache_data(ttl=300, show_spinner="Loading match details...")
def load_match_details(match_id: int) -> dict:
    return api_match(match_id)


@st.cache_data(ttl=300, show_spinner="Loading dates...")
def load_date_availability(start: str) -> list[dict]:
    return api_dates(start, 14)


@st.cache_data(ttl=600, show_spinner="Loading upcoming fixtures...")
def load_upcoming() -> list[dict]:
    return api_fixtures()


@st.cache_data(ttl=300, show_spinner="Loading team matches...")
def load_team_matches(league: str, season: str, team: str) -> dict:
    return api_team_matches(league, season, team)


@st.cache_data(ttl=300, show_spinner="Loading results...")
def load_result_days() -> list[dict]:
    return api_result_days()


@st.cache_data(ttl=300, show_spinner="Loading results...")
def load_results(day: str) -> dict:
    return api_results(day)


@st.cache_data(ttl=300, show_spinner="Loading insights...")
def load_insights(source: str) -> dict:
    return api_insights(source)


def _esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _number(value, digits: int = 2) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}"


def _pct(value, digits: int = 0) -> str:
    if value is None:
        return "—"
    if digits == 0:
        return f"{round(value * 100)}%"
    rounded = round(value * 1000) / 10
    text = f"{rounded:.1f}" if rounded != int(rounded) else f"{rounded:.0f}"
    return f"{text}%"


def _parse_kickoff(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _kick_short(value: str) -> str:
    """Sat 2 Jan, 15:00 — the detail-page kickoff label."""
    moment = _parse_kickoff(value)
    return f"{moment:%a} {moment.day} {moment:%b}, {moment:%H:%M}"


def _kick_padded(value: str) -> str:
    """Sat 02 Jan, 15:00 — the weekly-table kickoff label."""
    moment = _parse_kickoff(value)
    return f"{moment:%a} {moment.day:02d} {moment:%b}, {moment:%H:%M}"


def _season_label(season: str) -> str:
    parts = season.split("-")
    if len(parts) == 2 and len(parts[0]) == 4 and len(parts[1]) == 4:
        return f"{parts[0][-2:]}/{parts[1][-2:]}"
    return season


def _meeting_date(value: str) -> str:
    day = date.fromisoformat(value)
    return f"{day:%d} {day:%b}"


def _badge(name: str, crest: str | None, cls: str = "") -> str:
    content = f'<img src="{_esc(crest)}" alt="">' if crest else _esc(_team_initials(name))
    size = f" {cls}" if cls else ""
    return f'<span class="pp-badge{size}" aria-hidden="true">{content}</span>'


def _validation_badge(validation: dict | None) -> str:
    status = (validation or {}).get("status", "unavailable")
    labels = {"validated": "Tested", "experimental": "Not yet proven", "unavailable": "Not tested"}
    icons = {"validated": "✓", "experimental": "⚗", "unavailable": "?"}
    if validation and validation.get("model_loss") is not None and validation.get("baseline_loss") is not None:
        detail = (
            f"Tested on {validation['n']} past matches: model {validation['model_loss']:.3f} against "
            f"{validation['baseline_loss']:.3f} for no model (lower is better)."
        )
    else:
        detail = "This market has not been tested on past matches yet."
    tone = {"validated": "Tested", "experimental": "Experimental", "unavailable": "Unavailable"}[status]
    return (
        f'<span class="pp-vbadge pp-v{tone}" title="{_esc(detail)}" tabindex="0" '
        f'aria-label="{labels[status]}: {_esc(detail)}">'
        f'<span class="pp-vicon" aria-hidden="true">{icons[status]}</span>{labels[status]}</span>'
    )


def _prob_bar(forecast: dict | None, outcome: str | None = None,
             names: tuple[str, str, str] = ("Home", "Draw", "Away")) -> str:
    """The shared Home/Draw/Away bar: track, optional result marker, labels."""
    if not forecast:
        return '<p class="pp-muted">No forecast available.</p>'
    home, draw, away = forecast["p_home"], forecast["p_draw"], forecast["p_away"]
    pick = forecast.get("pick")
    values = (("H", names[0], home), ("D", names[1], draw), ("A", names[2], away))
    segments = "".join(
        f'<span class="pp-prob-seg{" pp-seg-pick" if code == pick else ""}" '
        f'style="width:{value * 100:.2f}%"></span>'
        for code, _, value in values
    )
    marker = ""
    if outcome:
        if outcome == "H":
            offset = home / 2
        elif outcome == "D":
            offset = home + draw / 2
        else:
            offset = home + draw + away / 2
        marker = f'<span class="pp-outcome-marker" style="left:{offset * 100:.2f}%"></span>'
    labels = "".join(
        f'<span class="{"pp-label-pick" if code == pick else ""}">'
        f'<span class="pp-label-name">{_esc(label)}</span><strong>{value:.0%}</strong></span>'
        for code, label, value in values
    )
    aria = ", ".join(f"{label} {value:.0%}" for _, label, value in values)
    return (
        f'<div class="pp-prob" role="img" aria-label="{_esc(aria)}">'
        f'<span class="pp-prob-wrap"><span class="pp-prob-track">{segments}</span>{marker}</span>'
        f'<div class="pp-prob-labels">{labels}</div></div>'
    )


def _evidence_rows(raw: list[str]) -> list[tuple[str, str | None]]:
    """Parse AI missing-evidence strings into (label, reason) checklist rows."""
    import re

    rows = []
    for item in raw or []:
        if not item:
            continue
        dash = re.match(
            r"^(.+?)\s*[-–—]\s*(?:unavailable|unverified|uncertain)\b[;,.:]?\s*(.*)$", item, re.I)
        if dash:
            label = dash.group(1).strip()
            reason = dash.group(2).strip().rstrip(".") or None
            rows.append((label[0].upper() + label[1:], reason))
            continue
        paren = re.match(r"^(.{3,80}?)\s*\(([^)]{3,})\)\s*[.?:]?$", item)
        if paren:
            label = paren.group(1).strip()
            reason = paren.group(2).strip().rstrip(".") or None
            rows.append((label[0].upper() + label[1:], reason))
            continue
        rows.append((item, None))
    return rows


CSS_BODY = """
* { box-sizing: border-box; }
.stApp, [data-testid="stAppViewContainer"] { background: var(--bg); color: var(--ink); }
.stApp { font-family: "Manrope", "Manrope Variable", system-ui, sans-serif; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbarActions"], [data-testid="stAppDeployButton"], [data-testid="stMainMenu"],
[data-testid="stStatusWidget"], footer { display: none; }
[data-testid="stMain"] { padding-top: 0; }
[data-testid="stMainBlockContainer"] { max-width: none; padding: 20px 28px 48px; }
[data-testid="stSidebar"] { min-width: 220px; max-width: 220px; background: var(--surface); border-right: 1px solid var(--line); }
[data-testid="stSidebar"] [data-testid="stSidebarContent"] { padding: 44px 14px 28px; }
[data-testid="stSidebar"] [data-testid="stSidebarHeader"] { position: absolute; top: 30px; right: 12px; z-index: 3; width: 44px; height: 44px; margin: 0; padding: 0; }
[data-testid="stSidebar"] [data-testid="stLogoSpacer"] { display: none; }
[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button { width: 44px; height: 44px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); color: var(--muted); }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: var(--muted); }
h1, h2, h3, h4 { color: var(--ink); letter-spacing: -.03em; }
h1 { margin: 0 0 14px; font-size: 24px; font-weight: 650; }
p, label, [data-testid="stCaptionContainer"] { color: var(--muted); }
div[data-testid="stButton"] button {
  min-height: 44px; border: 1px solid var(--line); border-radius: 10px;
  background: var(--surface); color: var(--muted); font-weight: 550;
  transition: background 150ms ease-out, border-color 150ms ease-out, color 150ms ease-out;
}
div[data-testid="stButton"] button:hover { border-color: var(--accent); color: var(--ink); }
div[data-testid="stButton"] button[kind="primary"] {
  border-color: var(--accent); background: var(--accent-soft); color: var(--accent);
}
[data-testid="stVerticalBlockBorderWrapper"] { border-color: var(--line); border-radius: 14px; background: var(--surface); }
[data-testid="stColumn"] { min-width: 0; }
[data-testid="stHorizontalBlock"] { min-width: 0; }
[data-testid="stMetric"] { padding: 14px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
[data-testid="stDataFrame"] { border: 1px solid var(--line); border-radius: 10px; }
/* Tabs: underline idiom like the web tab strip. */
[data-testid="stTabs"] { min-width: 0; max-width: 100%; }
[data-testid="stTabs"] div[role="tablist"] { flex-wrap: wrap; row-gap: 0; min-width: 0; }
[data-testid="stTabs"] [data-testid="stTab"], [data-testid="stTabs"] button[role="tab"] {
  min-height: 44px; padding: 8px 12px; border-bottom: 2px solid transparent;
  color: var(--muted); font-size: 13px; font-weight: 550; white-space: nowrap;
}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
  border-bottom-color: var(--accent); color: var(--accent); font-weight: 650;
}
[data-testid="stTabs"] div[data-testid="stTabBottom"] { display: none; }
.pp-brand { margin: 0 0 40px 4px; color: var(--ink); font-size: 21px; font-weight: 750; letter-spacing: -.05em; }
.pp-rail-note { position: fixed; bottom: 20px; left: 26px; color: var(--muted); font-size: 12px; }
.pp-header { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin: 0; }
.pp-header-brand { color: var(--ink); font-size: 15px; font-weight: 700; }
.pp-header-copy { margin-top: 2px; color: var(--muted); font-size: 12px; }
.pp-time { color: var(--muted); font-size: 12px; white-space: nowrap; }
.st-key-theme-toggle div[data-testid="stButton"] button { width: 44px; height: 44px; margin-left: auto; border-radius: 10px; font-size: 18px; }
[class*="st-key-nav-"] div[data-testid="stButton"] button { justify-content: flex-start; min-height: 58px; border-color: transparent; background: transparent; text-align: left; }
[class*="st-key-nav-"] div[data-testid="stButton"] button[kind="primary"] { border-color: transparent; background: var(--accent-soft); color: var(--accent); }

/* Overlay buttons: transparent Streamlit buttons stacked over HTML visuals. */
[class*="st-key-pp-overlay-"] { position: absolute; inset: 0; z-index: 5; }
[class*="st-key-pp-overlay-"] [data-testid="stButton"] { width: 100%; height: 100%; margin: 0; }
[class*="st-key-pp-overlay-"] div[data-testid="stButton"] button {
  width: 100%; height: 100%; min-height: 100%; padding: 0; border: 0; border-radius: 8px;
  background: transparent; color: transparent; opacity: 0; cursor: pointer;
}

/* ---- matches page ---- */
.pp-matchday-hero {
  display: flex; align-items: center; justify-content: space-between; gap: 24px;
  margin: 0 0 12px; padding: 10px 18px;
  border: 1px solid var(--line); border-radius: 16px;
  background: linear-gradient(110deg, var(--surface), color-mix(in srgb, var(--accent-soft) 48%, var(--surface)));
  box-shadow: var(--shadow);
}
.pp-matchday-main { display: flex; align-items: center; gap: 12px; min-width: 0; }
.pp-matchday-icon { display: grid; flex: 0 0 38px; place-items: center; width: 38px; height: 38px; border-radius: 11px; background: var(--accent-soft); color: var(--accent); }
.pp-matchday-icon svg { width: 19px; height: 19px; fill: none; stroke: currentColor; stroke-linecap: round; stroke-linejoin: round; stroke-width: 1.8; }
.pp-matchday-eyebrow { margin-bottom: 1px; color: var(--accent); font-size: 9px; font-weight: 750; letter-spacing: .12em; }
.pp-matchday-title { margin: 0; color: var(--ink); font-size: 17px; font-weight: 650; line-height: 1.2; letter-spacing: -.03em; }
.pp-matchday-date { margin-top: 1px; color: var(--muted); font-size: 11px; }
.pp-matchday-stats { display: flex; align-items: stretch; flex: 0 0 auto; }
.pp-matchday-stat { display: grid; align-content: center; gap: 1px; min-width: 72px; padding: 0 16px; border-left: 1px solid var(--line); }
.pp-matchday-stat strong { color: var(--ink); font-size: 18px; font-weight: 750; font-variant-numeric: tabular-nums; line-height: 1.15; }
.pp-matchday-stat span { color: var(--muted); font-size: 10px; }
.st-key-date-strip { margin-bottom: 8px; }
.st-key-date-strip [data-testid="stHorizontalBlock"] { align-items: center; gap: 8px; }
.st-key-date-arrow div[data-testid="stButton"] button { min-width: 44px; width: 44px; height: 44px; padding: 0; font-size: 18px; }
[class*="st-key-date-chip-"] { position: relative; min-height: 56px; }
.pp-date-chip { display: grid; gap: 1px; min-width: 76px; min-height: 48px; padding: 4px 12px; border-radius: 10px; color: var(--muted); text-align: center; }
.st-key-date-chip:hover .pp-date-chip { background: var(--surface-2); color: var(--ink); }
.pp-date-chip-sel { background: var(--accent-soft); color: var(--accent); font-weight: 650; }
.pp-date-chip-empty { opacity: .55; }
.pp-date-label { font-size: 13px; white-space: nowrap; }
.pp-date-value { font-size: 11px; font-variant-numeric: tabular-nums; }
.pp-date-dot { width: 5px; height: 5px; margin: 2px auto 0; border-radius: 50%; background: var(--accent); }
.st-key-league-strip { margin-bottom: 4px; }
.st-key-league-strip [data-testid="stHorizontalBlock"] { align-items: center; gap: 8px; overflow-x: auto; padding: 1px 0 4px; scrollbar-width: none; }
.st-key-league-strip [data-testid="stHorizontalBlock"]::-webkit-scrollbar { display: none; }
.st-key-league-strip [data-testid="stColumn"] { width: auto !important; min-width: 0 !important; flex: 0 0 auto !important; }
[class*="st-key-league-chip-"] { position: relative; min-height: 44px; }
.pp-league-chip { display: inline-flex; align-items: center; gap: 7px; min-height: 44px; padding: 5px 12px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); color: var(--muted); font-size: 12px; white-space: nowrap; }
.st-key-league-chip:hover .pp-league-chip { color: var(--ink); border-color: var(--muted); }
.pp-league-chip-sel { border-color: var(--accent); background: var(--accent-soft); color: var(--accent); font-weight: 650; }
.pp-league-chip-empty { opacity: .6; }
.pp-league-chip img { width: 19px; height: 19px; object-fit: contain; }
.pp-chip-count { font-variant-numeric: tabular-nums; }
.pp-list-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin: 10px 0 10px; }
.pp-list-head h2 { margin: 0; color: var(--ink); font-size: 17px; font-weight: 650; letter-spacing: -.02em; }
.pp-list-head span { color: var(--muted); font-size: 12px; white-space: nowrap; }
.pp-league-head { display: flex; align-items: center; gap: 9px; min-height: 48px; margin-top: 14px; border-bottom: 1px solid var(--line); }
.pp-league-head img { width: 22px; height: 22px; object-fit: contain; }
.pp-league-name { flex: 1; color: var(--ink); font-size: 14px; font-weight: 650; }
.pp-league-count { color: var(--muted); font-size: 12px; font-variant-numeric: tabular-nums; }
.pp-league-head .pp-chev { width: 17px; height: 17px; color: var(--muted); }
.pp-league-head .pp-chev svg { width: 17px; height: 17px; }
[class*="st-key-match-row-"] { position: relative; border-bottom: 1px solid var(--line); }
[class*="st-key-match-row-"]:hover { background: color-mix(in srgb, var(--surface-2) 55%, transparent); }
[class*="st-key-match-row-"]:has(button[kind="primary"]) { background: color-mix(in srgb, var(--accent-soft) 60%, transparent); }
.pp-match-row { min-height: 80px; }
.pp-row-grid { display: grid; grid-template-columns: 58px minmax(90px, 1fr) minmax(114px, 42%) 18px; align-items: center; gap: 12px; min-height: 80px; padding: 10px 0; }
.pp-row-time { display: grid; gap: 2px; color: var(--muted); font-size: 11px; font-variant-numeric: tabular-nums; line-height: 1.3; }
.pp-row-time strong { color: var(--ink); font-size: 13px; font-weight: 650; }
.pp-teams { display: grid; gap: 5px; min-width: 0; }
.pp-team-line { display: flex; align-items: center; gap: 7px; min-width: 0; color: var(--ink); }
.pp-team-name { overflow: hidden; font-size: 13px; font-weight: 550; text-overflow: ellipsis; white-space: nowrap; }
.pp-badge { display: grid; flex: 0 0 24px; place-items: center; width: 24px; height: 24px; overflow: hidden; border: 1px solid var(--line); border-radius: 50%; background: var(--surface-2); color: var(--ink); font-size: 9px; font-weight: 650; }
.pp-badge img { width: 100%; height: 100%; object-fit: contain; }
.pp-badge-lg { flex-basis: 44px; width: 44px; height: 44px; font-size: 13px; }
.pp-badge-sm { flex-basis: 22px; width: 22px; height: 22px; font-size: 8px; }
.pp-flag-chip { width: fit-content; padding: 2px 8px; border-radius: 999px; background: var(--surface-2); color: var(--muted); font-size: 10px; }
.pp-prob { display: grid; gap: 5px; min-width: 0; }
.pp-prob-wrap { position: relative; display: block; }
.pp-prob-track { display: flex; width: 100%; height: 10px; overflow: hidden; border-radius: 999px; background: var(--surface-2); }
.pp-prob-seg { display: block; min-width: 0; height: 100%; background: #858f9e; }
.pp-prob-seg + .pp-prob-seg { border-left: 1px solid var(--bg); }
.pp-seg-pick { background: var(--accent); box-shadow: inset 0 2px 0 color-mix(in srgb, var(--ink) 45%, transparent); }
.pp-outcome-marker { position: absolute; top: -3px; width: 2px; height: 16px; background: var(--ink); transform: translateX(-1px); }
.pp-prob-labels { display: grid; grid-template-columns: repeat(3, 1fr); gap: 3px; margin-top: 2px; color: var(--muted); font-size: 10px; font-variant-numeric: tabular-nums; text-align: center; }
.pp-prob-labels > span { display: grid; gap: 1px; min-width: 0; }
.pp-label-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pp-prob-labels strong { color: var(--ink); font-weight: 550; }
.pp-label-pick { color: var(--accent); font-weight: 750; }
.pp-label-pick strong { color: var(--accent); }
.pp-pick-text { margin-top: 4px; color: var(--muted); font-size: 10px; text-align: right; }
.pp-result-badge { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; font-weight: 650; white-space: nowrap; }
.pp-result-badge.hit { color: var(--hit); }
.pp-result-badge.miss { color: var(--miss); }
.pp-row-chevron { display: flex; justify-content: flex-end; color: var(--muted); }
.pp-row-chevron svg { width: 16px; height: 16px; }
.pp-row-expanded { display: grid; gap: 10px; padding: 0 0 14px 70px; color: var(--muted); font-size: 12px; }
.pp-quick-stats { display: flex; flex-wrap: wrap; gap: 8px 18px; }
.pp-quick-stats strong { color: var(--ink); font-weight: 650; font-variant-numeric: tabular-nums; }
.pp-empty-box { display: grid; gap: 8px; justify-items: start; padding: 32px 0; color: var(--muted); }
.pp-empty-box strong { color: var(--ink); font-size: 15px; font-weight: 650; }
.pp-text-link div[data-testid="stButton"] button { justify-content: flex-start; min-height: 44px; padding: 0; border: 0; background: transparent; color: var(--accent); font-size: 12px; font-weight: 650; }
.pp-text-link div[data-testid="stButton"] button:hover { text-decoration: underline; color: var(--accent); }
.st-key-goto-next div[data-testid="stButton"] button { justify-content: flex-start; min-height: 44px; padding: 0; border: 0; background: transparent; color: var(--accent); font-size: 12px; font-weight: 650; }
.st-key-goto-next div[data-testid="stButton"] button:hover { text-decoration: underline; color: var(--accent); }
.pp-detail-placeholder { position: sticky; top: 24px; padding: 20px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }
.pp-placeholder-title { margin-bottom: 5px; color: var(--ink); font-size: 15px; font-weight: 650; }
.pp-detail-placeholder p { margin: 0 0 3px; color: var(--muted); font-size: 13px; }

/* ---- match details ---- */
.pp-detail-sticky { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 44px; margin-bottom: 12px; border-bottom: 1px solid var(--line); }
.pp-detail-league { color: var(--ink); font-size: 14px; font-weight: 650; }
.pp-detail-kickoff { color: var(--muted); font-size: 12px; }
.pp-detail-hero { padding: 18px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }
.pp-detail-teams { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 12px; margin-bottom: 4px; }
.pp-detail-team { display: grid; justify-items: center; gap: 8px; text-align: center; }
.pp-detail-team-name { color: var(--ink); font-size: 15px; font-weight: 650; }
.pp-detail-vs { color: var(--muted); font-size: 12px; }
.pp-detail-score { color: var(--ink); font-size: 24px; font-weight: 750; font-variant-numeric: tabular-nums; text-align: center; }
.pp-plain-explain { margin-top: 12px; color: var(--muted); font-size: 13px; }
.pp-forecast-result { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 14px; margin-top: 20px; padding-top: 14px; border-top: 1px solid var(--line); }
.pp-forecast-result > div { display: grid; }
.pp-forecast-value { margin-top: 3px; color: var(--ink); font-size: 13px; font-weight: 650; font-variant-numeric: tabular-nums; }
.pp-stat-label { display: block; color: var(--muted); font-size: 11px; }
.pp-flag-row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 14px; }
.pp-section-title { margin: 6px 0 10px; color: var(--ink); font-size: 16px; font-weight: 650; }
.pp-subtitle { margin: 22px 0 10px; color: var(--ink); font-size: 14px; font-weight: 650; }
.pp-muted { color: var(--muted); }
.pp-calm-empty { padding: 26px 18px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
.pp-outcome-bar { display: grid; gap: 7px; margin: 4px 0 0; }
.pp-outcome-bar .pp-prob-track { height: 12px; }
.pp-outcome-labels { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; color: var(--muted); font-size: 11px; font-variant-numeric: tabular-nums; }
.pp-outcome-labels > span { display: grid; gap: 1px; min-width: 0; }
.pp-outcome-labels strong { color: var(--ink); font-weight: 600; }
.pp-key-figures { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1px; margin-top: 16px; border: 1px solid var(--line); background: var(--line); }
.pp-key-figure { display: grid; align-content: start; gap: 4px; min-height: 108px; padding: 12px; background: var(--surface); }
.pp-key-figure-value { color: var(--ink); font-size: 22px; font-weight: 650; font-variant-numeric: tabular-nums; }
.pp-key-figure-note { color: var(--muted); font-size: 11px; font-variant-numeric: tabular-nums; }
.pp-vbadge { display: inline-flex; align-items: center; gap: 4px; width: fit-content; margin-top: 2px; padding: 2px 8px; border: 1px solid var(--line); border-radius: 999px; color: var(--muted); font-size: 10px; font-weight: 600; white-space: nowrap; cursor: help; }
.pp-vicon { font-size: 10px; line-height: 1; }
.pp-vTested { border-color: color-mix(in srgb, var(--hit) 45%, var(--line)); color: var(--hit); }
.pp-vExperimental { border-color: color-mix(in srgb, var(--warn) 55%, var(--line)); color: var(--warn); }
.pp-expected { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 12px; padding: 16px 0; }
.pp-expected-side { display: grid; gap: 3px; text-align: center; }
.pp-expected-value { color: var(--ink); font-size: 30px; font-weight: 650; font-variant-numeric: tabular-nums; line-height: 1.1; }
.pp-expected-total { padding: 4px 12px; border-radius: 999px; background: var(--surface-2); color: var(--muted); font-size: 12px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.pp-ladder { display: grid; gap: 4px; }
.pp-ladder-row { display: grid; grid-template-columns: 76px minmax(60px, 1fr) 46px 68px; align-items: center; gap: 10px; min-height: 34px; padding: 3px 8px; border-radius: 8px; font-size: 12px; }
.pp-ladder-row-hl { background: var(--surface-2); }
.pp-ladder-label { color: var(--muted); white-space: nowrap; }
.pp-ladder-value { color: var(--ink); font-variant-numeric: tabular-nums; font-weight: 650; text-align: right; }
.pp-ladder-under { color: var(--muted); font-size: 11px; font-variant-numeric: tabular-nums; text-align: right; white-space: nowrap; }
.pp-thin-bar { display: block; height: 7px; overflow: hidden; border-radius: 999px; background: var(--surface-2); }
.pp-thin-bar > span { display: block; height: 100%; border-radius: inherit; background: #858f9e; }
.pp-thin-bar-hl > span { background: var(--accent); }
.pp-stat-bar { display: grid; gap: 6px; margin: 14px 0; }
.pp-stat-bar-label { display: flex; align-items: center; justify-content: space-between; gap: 12px; color: var(--ink); font-size: 13px; }
.pp-stat-bar-label strong { font-variant-numeric: tabular-nums; }
.pp-progress { height: 9px; overflow: hidden; border-radius: 999px; background: var(--surface-2); }
.pp-progress > span { display: block; height: 100%; border-radius: inherit; background: var(--accent); }
.pp-score-list { display: grid; gap: 5px; }
.pp-score-row { display: grid; grid-template-columns: 62px minmax(60px, 1fr) 46px; align-items: center; gap: 10px; min-height: 32px; color: var(--ink); font-size: 13px; }
.pp-score-name { font-variant-numeric: tabular-nums; font-weight: 650; }
.pp-score-value { font-variant-numeric: tabular-nums; font-weight: 650; text-align: right; }
.pp-score-grid { width: 100%; max-width: 640px; margin-top: 10px; border-collapse: separate; border-spacing: 2px; color: var(--ink); font-size: 10px; font-variant-numeric: tabular-nums; }
.pp-score-grid caption { padding-bottom: 8px; color: var(--muted); font-size: 11px; text-align: left; }
.pp-score-grid th { padding: 2px; color: var(--muted); font-weight: 600; text-align: center; }
.pp-score-grid td { position: relative; height: 26px; padding: 0; border-radius: 4px; text-align: center; }
.pp-score-cell-value { position: relative; z-index: 1; }
.pp-score-cell-top { outline: 2px solid var(--ink); outline-offset: -2px; }
.pp-grid-note { margin-top: 8px; color: var(--muted); font-size: 11px; font-variant-numeric: tabular-nums; }
.pp-badge-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }
.pp-chip-row { display: flex; flex-wrap: wrap; gap: 7px; }
.pp-corner-chip { display: inline-flex; align-items: center; gap: 6px; padding: 6px 11px; border: 1px solid var(--line); border-radius: 999px; color: var(--ink); font-size: 12px; }
.pp-corner-chip strong { font-variant-numeric: tabular-nums; }
.pp-two-column { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 16px; }
.pp-corner-side-card { padding: 13px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
.pp-corner-side-title { margin-bottom: 9px; color: var(--ink); font-size: 13px; font-weight: 650; }
.pp-corner-team-row { display: grid; grid-template-columns: 52px minmax(24px, 1fr) 40px; align-items: center; gap: 8px; min-height: 28px; color: var(--muted); font-size: 12px; }
.pp-corner-team-row strong { color: var(--ink); font-variant-numeric: tabular-nums; text-align: right; }
.pp-card { margin-top: 16px; padding: 15px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
.pp-card-distinct { border-left: 3px solid var(--accent); background: var(--surface-2); }
.pp-card-title { margin-bottom: 11px; color: var(--ink); font-size: 13px; font-weight: 650; }
.pp-card-table { display: grid; gap: 1px; border: 1px solid var(--line); background: var(--line); }
.pp-card-row { display: grid; gap: 8px; padding: 8px 10px; background: var(--surface); color: var(--ink); font-size: 11px; }
.pp-card-row:first-child { background: var(--surface-2); color: var(--muted); font-weight: 650; }
.pp-card-row-5 { grid-template-columns: minmax(0, 1.6fr) repeat(4, minmax(0, 1fr)); }
.pp-card-row-2 { grid-template-columns: minmax(0, 1.6fr) repeat(1, minmax(0, 1fr)); }
.pp-card-row span:not(:first-child) { font-variant-numeric: tabular-nums; text-align: right; }
.pp-h2h-meeting-list { display: grid; gap: 6px; margin-bottom: 12px; }
.pp-h2h-meeting { display: grid; grid-template-columns: 96px minmax(0, 1fr) 56px; align-items: center; gap: 10px; min-height: 32px; padding: 5px 9px; border-radius: 8px; background: var(--surface); color: var(--ink); font-size: 11px; }
.pp-h2h-meeting time { color: var(--muted); }
.pp-h2h-meeting-teams { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pp-h2h-meeting-corners { font-variant-numeric: tabular-nums; font-weight: 650; text-align: right; }
.pp-form-panel { overflow: hidden; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }
.pp-form-heading { display: flex; align-items: center; gap: 9px; padding: 14px 16px 0; color: var(--ink); font-size: 15px; font-weight: 700; }
.pp-form-heading svg { width: 20px; height: 20px; fill: var(--accent); }
.pp-form-teams { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); margin: 14px 0 16px; }
.pp-form-team { display: grid; justify-items: center; align-content: start; gap: 8px; min-width: 0; padding: 0 12px; text-align: center; }
.pp-form-team + .pp-form-team { border-left: 1px solid var(--line); }
.pp-form-team-name { overflow: hidden; max-width: 100%; color: var(--ink); font-size: 14px; font-weight: 650; text-overflow: ellipsis; white-space: nowrap; }
.pp-form-results { display: flex; align-items: center; gap: 6px; max-width: 100%; }
.pp-form-result { display: grid; flex: 0 0 28px; place-items: center; width: 28px; height: 28px; border-radius: 50%; background: #64748b; color: #fff; font-size: 11px; font-weight: 700; }
.pp-form-win { background: var(--hit); }
.pp-form-loss { background: var(--miss); }
.pp-form-sequence { color: var(--muted); font-size: 12px; font-variant-numeric: tabular-nums; letter-spacing: .02em; }
.pp-form-empty { color: var(--muted); font-size: 12px; }
.pp-form-stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); overflow: hidden; border-top: 1px solid var(--line); background: var(--surface-2); }
.pp-form-stat { display: flex; align-items: center; justify-content: center; gap: 10px; min-width: 0; min-height: 72px; padding: 10px 12px; }
.pp-form-stat + .pp-form-stat { border-left: 1px solid var(--line); }
.pp-form-stat svg { flex: 0 0 27px; width: 27px; height: 27px; color: var(--accent); fill: none; stroke: currentColor; stroke-linecap: round; stroke-linejoin: round; stroke-width: 1.8; }
.pp-form-stat:first-child svg { fill: var(--accent); stroke: none; }
.pp-form-stat-copy { display: grid; gap: 1px; min-width: 0; }
.pp-form-stat-label { overflow: hidden; color: var(--muted); font-size: 11px; text-overflow: ellipsis; white-space: nowrap; }
.pp-form-stat-value { color: var(--ink); font-size: 17px; font-weight: 700; font-variant-numeric: tabular-nums; white-space: nowrap; }
.pp-h2h-groups { display: grid; gap: 18px; }
.pp-h2h-group { display: grid; gap: 8px; }
.pp-h2h-head { display: flex; align-items: center; gap: 9px; }
.pp-h2h-head img { flex: 0 0 24px; width: 24px; height: 24px; object-fit: contain; }
.pp-h2h-league { color: var(--ink); font-size: 13px; font-weight: 700; }
.pp-h2h-country { color: var(--muted); font-size: 11px; }
.pp-h2h-list { display: grid; gap: 8px; }
.pp-h2h-card { display: grid; grid-template-columns: 58px minmax(0, 1fr); align-items: center; min-height: 70px; padding: 8px 10px; border-radius: 10px; background: var(--surface-2); }
.pp-h2h-date { display: grid; align-content: center; gap: 1px; min-height: 42px; padding-right: 8px; border-right: 1px solid var(--line); text-align: center; }
.pp-h2h-date time { color: var(--muted); font-size: 10px; text-transform: uppercase; }
.pp-h2h-date span { color: var(--ink); font-size: 11px; font-weight: 600; }
.pp-h2h-teams { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 7px; padding-left: 9px; }
.pp-h2h-side { display: flex; align-items: center; gap: 5px; min-width: 0; }
.pp-h2h-home { justify-content: flex-end; }
.pp-h2h-away { justify-content: flex-start; }
.pp-h2h-team-name { overflow: hidden; color: var(--ink); font-size: 13px; font-weight: 600; text-overflow: ellipsis; white-space: nowrap; }
.pp-h2h-score { display: flex; align-items: center; gap: 5px; color: var(--ink); font-size: 16px; font-weight: 700; font-variant-numeric: tabular-nums; white-space: nowrap; }
.pp-h2h-score span + span::before { margin-right: 5px; color: var(--muted); content: "–"; }
.pp-team-empty { padding: 18px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); color: var(--muted); font-size: 13px; }
.pp-side-picker { display: inline-flex; gap: 6px; margin: 0 0 12px; }
.pp-side-picker div[data-testid="stButton"] button { min-height: 36px; padding: 0 14px; border-radius: 999px; font-size: 12px; }

/* ---- AI analysis panel ---- */
.pp-ai-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.pp-ai-pill { flex: 0 0 auto; padding: 4px 10px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface-2); color: var(--ink); font-size: 11px; font-weight: 650; letter-spacing: .01em; }
.pp-ai-pill-review { color: var(--miss); border-color: color-mix(in srgb, var(--miss) 35%, var(--line)); }
.pp-ai-pill-adjust { color: var(--hit); border-color: color-mix(in srgb, var(--hit) 35%, var(--line)); }
.pp-ai-verdict-line { margin: 6px 0 0; color: var(--muted); font-size: 13px; }
.st-key-ai-tabs { position: relative; margin-top: 14px; }
.pp-ai-tabs-box { display: flex; gap: 4px; width: 100%; padding: 4px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); }
.pp-ai-tab { display: inline-grid; flex: 1; place-items: center; min-height: 34px; padding: 4px 6px; border-radius: 7px; color: var(--muted); font-size: 12.5px; font-weight: 600; white-space: nowrap; }
.pp-ai-tab-active { background: var(--accent-soft); color: var(--accent); font-weight: 650; }
.st-key-pp-overlay-ai-0, .st-key-pp-overlay-ai-1, .st-key-pp-overlay-ai-2 { position: absolute; top: 4px; bottom: 4px; z-index: 5; }
.st-key-pp-overlay-ai-0 { left: 4px; width: calc(33.33% - 6px); }
.st-key-pp-overlay-ai-1 { left: calc(33.33% - 2px); width: calc(33.34% - 5px); }
.st-key-pp-overlay-ai-2 { left: calc(66.66% + 0px); width: calc(33.34% - 4px); }
.pp-ai-panel { margin-top: 14px; padding: 15px 18px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
.pp-ai-panel-title { margin: 0 0 6px; color: var(--ink); font-size: 13px; font-weight: 700; }
.pp-ai-panel-body { max-width: 68ch; margin: 0; color: var(--muted); font-size: 13px; line-height: 1.55; }
.pp-ai-note { margin: 14px 0 0; color: var(--muted); font-size: 12px; line-height: 1.5; max-width: 62ch; }
.pp-ai-evidence-list { margin-top: 10px; border-top: 1px solid var(--line); }
.pp-ai-evidence-row { display: grid; grid-template-columns: minmax(104px, 148px) minmax(0, 1fr); gap: 2px 14px; padding: 8px 0; border-bottom: 1px solid var(--line); }
.pp-ai-evidence-row:last-child { border-bottom: 0; padding-bottom: 2px; }
.pp-ai-evidence-label { color: var(--ink); font-size: 12.5px; font-weight: 600; line-height: 1.45; }
.pp-ai-evidence-reason { color: var(--muted); font-size: 12.5px; line-height: 1.5; }
.pp-ai-board { display: grid; gap: 2px; margin-top: 8px; }
.pp-ai-board-head, .pp-ai-board-row { display: grid; grid-template-columns: 64px repeat(3, minmax(0, 1fr)); gap: 14px; align-items: end; }
.pp-ai-board-head { border-bottom: 1px solid var(--line); }
.pp-ai-outcome { padding-bottom: 6px; color: var(--muted); font-size: 11px; font-weight: 600; }
.pp-ai-board-row { padding: 8px 0; border-bottom: 1px solid var(--line); }
.pp-ai-board-row:last-child { border-bottom: 0; padding-bottom: 2px; }
.pp-ai-board-label { align-self: center; color: var(--muted); font-size: 12px; font-weight: 550; }
.pp-ai-board-row-final .pp-ai-board-label { color: var(--ink); font-weight: 700; }
.pp-ai-cell { position: relative; display: grid; gap: 4px; justify-items: start; }
.pp-ai-pct { color: var(--ink); font-size: 17px; font-weight: 650; font-variant-numeric: tabular-nums; letter-spacing: -.01em; }
.pp-ai-board-row:not(.pp-ai-board-row-final) .pp-ai-pct { color: var(--muted); font-size: 14px; font-weight: 550; }
.pp-ai-meter { width: 100%; height: 4px; overflow: hidden; border-radius: 2px; background: var(--surface-2); }
.pp-ai-meter-fill { display: block; height: 100%; border-radius: 2px; background: #858f9e; }
.pp-ai-board-row-final .pp-ai-meter-fill { background: color-mix(in srgb, var(--ink) 55%, var(--surface-2)); }
.pp-ai-meter-fill-pick { background: var(--accent) !important; }
.pp-ai-pick-tag { position: absolute; top: -1px; right: 0; padding: 2px 7px; border-radius: 999px; background: color-mix(in srgb, var(--accent) 14%, var(--surface)); color: var(--accent); font-size: 10px; font-weight: 700; }
.pp-ai-summary { max-width: 72ch; margin: 2px 0 14px; color: var(--ink); font-size: 13px; line-height: 1.6; }
.pp-ai-factor-cols { display: grid; gap: 14px 32px; grid-template-columns: repeat(2, minmax(0, 1fr)); }
.pp-ai-factor-block { min-width: 0; }
.pp-ai-factor-head { margin: 0 0 8px; color: var(--muted); font-size: 11.5px; font-weight: 650; }
.pp-ai-factor-list { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }
.pp-ai-factor-item { display: grid; grid-template-columns: 12px minmax(0, 1fr); gap: 9px; color: var(--ink); font-size: 12.5px; line-height: 1.5; }
.pp-ai-factor-mark { color: var(--muted); font-weight: 750; }
.pp-ai-draw { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 2px 10px; margin: 14px 0 0; padding-top: 12px; border-top: 1px solid var(--line); color: var(--muted); font-size: 12.5px; line-height: 1.5; }
.pp-ai-draw-label { color: var(--ink); font-size: 11.5px; font-weight: 700; line-height: 1.5; }
.pp-ai-quality-ok { margin: 2px 0 0; color: var(--muted); font-size: 12.5px; }
.pp-ai-meta { margin: 16px 0 4px; color: var(--muted); font-size: 11.5px; }
.pp-ai-disclaimer { max-width: 74ch; margin: 0; color: var(--muted); font-size: 11px; line-height: 1.5; }
.pp-ai-empty-lead { margin: 0 0 6px; color: var(--ink); font-size: 14px; font-weight: 650; }

/* ---- weekly page ---- */
.pp-weekly-header { display: flex; align-items: center; justify-content: space-between; gap: 24px; margin-bottom: 20px; }
.pp-weekly-copy { min-width: 0; }
.pp-weekly-title { margin: 0; color: var(--ink); font-size: 25px; font-weight: 750; letter-spacing: -.04em; }
.pp-weekly-intro, .pp-weekly-date, .pp-weekly-note { color: var(--muted); font-size: 12px; }
.pp-weekly-intro { max-width: 640px; margin-top: 5px; }
.pp-weekly-date { margin-top: 5px; font-size: 11px; }
.pp-weekly-metrics { display: grid; grid-template-columns: repeat(2, minmax(210px, 1fr)); flex: 0 1 550px; gap: 12px; }
.pp-weekly-metric { display: grid; grid-template-columns: 40px minmax(0, 1fr); grid-template-rows: auto auto; align-items: center; gap: 2px 12px; min-height: 82px; padding: 13px 15px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }
.pp-weekly-metric-icon { display: grid; grid-row: 1 / span 2; place-items: center; width: 40px; height: 40px; border-radius: 50%; background: var(--accent-soft); color: var(--accent); }
.pp-weekly-metric-icon svg { width: 21px; height: 21px; fill: none; stroke: currentColor; stroke-width: 1.8; }
.pp-weekly-metric-label { color: var(--muted); font-size: 10px; line-height: 1.35; }
.pp-weekly-metric-value { color: var(--ink); font-size: 20px; font-weight: 750; font-variant-numeric: tabular-nums; }
.pp-weekly-count { display: flex; justify-content: flex-end; margin-bottom: 8px; color: var(--muted); font-size: 11px; }
.pp-weekly-section { margin-top: 28px; }
.pp-weekly-score-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.pp-weekly-score-title { display: flex; align-items: center; gap: 9px; }
.pp-weekly-score-title svg { width: 23px; height: 23px; color: var(--accent); fill: none; stroke: currentColor; stroke-linecap: round; stroke-linejoin: round; stroke-width: 1.8; }
.pp-weekly-score-title h2 { margin: 0; color: var(--ink); font-size: 17px; font-weight: 700; }
.pp-weekly-score-head > span { color: var(--muted); font-size: 12px; white-space: nowrap; }
.pp-weekly-note { margin: 5px 0 12px; }
.st-key-weekly-filter-row { margin-bottom: 14px; padding-bottom: 14px; border-bottom: 1px solid var(--line); }
.st-key-weekly-filter-row [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; gap: 8px; }
.st-key-weekly-filter-row [data-testid="stColumn"] { width: auto !important; min-width: 0 !important; flex: 0 0 auto !important; }
.st-key-weekly-filter-chip div[data-testid="stButton"] button { min-height: 40px; padding: 0 16px; border-radius: 999px; font-size: 12px; font-weight: 600; white-space: nowrap; }
.st-key-weekly-filter-chip div[data-testid="stButton"] button[kind="primary"] { border-color: var(--accent); background: var(--accent); color: #fff; }
.pp-weekly-table-head { display: grid; grid-template-columns: minmax(142px, .75fr) minmax(0, 2fr) minmax(110px, .65fr) 72px 18px; align-items: center; gap: 14px; padding: 0 18px 9px; color: var(--muted); font-size: 10px; font-weight: 650; letter-spacing: .04em; text-transform: uppercase; }
.pp-weekly-league { overflow: hidden; margin-top: 10px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }
.pp-weekly-league > summary { display: flex; align-items: center; gap: 9px; min-height: 48px; padding: 0 15px; background: var(--surface-2); cursor: pointer; list-style: none; }
.pp-weekly-league > summary::-webkit-details-marker, .pp-weekly-match > summary::-webkit-details-marker { display: none; }
.pp-weekly-league > summary img { flex: 0 0 23px; width: 23px; height: 23px; object-fit: contain; }
.pp-weekly-league-name { color: var(--ink); font-size: 13px; font-weight: 700; }
.pp-weekly-league-count { color: var(--muted); font-size: 12px; }
[class*="st-key-weekly-league-"] { overflow: hidden; }
.pp-weekly-league-head { display: flex; align-items: center; gap: 9px; min-height: 48px; padding: 0 15px; background: var(--surface-2); }
.pp-weekly-league-head img { flex: 0 0 23px; width: 23px; height: 23px; object-fit: contain; }
.pp-weekly-league-head strong { color: var(--ink); font-size: 13px; font-weight: 700; }
.pp-weekly-league-head span { color: var(--muted); font-size: 12px; }
.pp-weekly-league-head .pp-weekly-chevron { margin-left: auto; }
.pp-weekly-row-open .pp-weekly-chevron, .pp-weekly-league-head .pp-weekly-chevron { transform: none; }
.pp-weekly-row-open .pp-weekly-chevron { transform: rotate(180deg); }
[class*="st-key-weekly-row-"] { border-bottom: 1px solid var(--line); }
[class*="st-key-weekly-row-"]:last-child { border-bottom: 0; }
[class*="st-key-weekly-row-"]:hover .pp-weekly-row-summary { background: color-mix(in srgb, var(--surface-2) 55%, transparent); }
.st-key-weekly-link { padding: 0 18px 14px; background: color-mix(in srgb, var(--surface-2) 42%, var(--surface)); }
.st-key-weekly-link div[data-testid="stButton"] button { justify-content: flex-start; min-height: 30px; padding: 0; border: 0; background: transparent; color: var(--accent); font-size: 11px; font-weight: 650; }
.st-key-weekly-link div[data-testid="stButton"] button:hover { text-decoration: underline; color: var(--accent); }
[class*="st-key-weekly-score-"] { position: relative; }
[class*="st-key-weekly-score-"]:hover .pp-weekly-score-card { border-color: var(--muted); }
.pp-weekly-chevron { width: 16px; height: 16px; margin-left: auto; color: var(--muted); transition: transform 160ms ease-out; }
.pp-weekly-league[open] > summary .pp-weekly-chevron, .pp-weekly-match[open] > summary .pp-weekly-chevron { transform: rotate(180deg); }
.pp-weekly-rows { border-top: 1px solid var(--line); }
.pp-weekly-match { border-bottom: 1px solid var(--line); }
.pp-weekly-match:last-child { border-bottom: 0; }
.pp-weekly-row-summary { display: grid; grid-template-columns: minmax(142px, .75fr) minmax(0, 2fr) minmax(110px, .65fr) 72px 18px; align-items: center; gap: 14px; min-height: 64px; padding: 8px 18px; cursor: pointer; list-style: none; }
.pp-weekly-row-summary:hover { background: color-mix(in srgb, var(--surface-2) 55%, transparent); }
.pp-weekly-date-cell { color: var(--muted); font-size: 12px; white-space: nowrap; }
.pp-weekly-match-teams { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 10px; min-width: 0; }
.pp-weekly-team { display: flex; align-items: center; gap: 7px; min-width: 0; color: var(--ink); }
.pp-weekly-team strong { overflow: hidden; font-size: 12px; font-weight: 650; text-overflow: ellipsis; white-space: nowrap; }
.pp-weekly-vs { color: var(--muted); font-size: 11px; }
.pp-weekly-prediction { width: fit-content; padding: 5px 11px; border: 1px solid var(--accent); border-radius: 8px; background: var(--accent-soft); color: var(--accent); font-size: 11px; font-weight: 700; text-align: center; white-space: nowrap; }
.pp-weekly-probability { color: var(--accent); font-size: 15px; font-weight: 750; font-variant-numeric: tabular-nums; text-align: right; }
.pp-weekly-row-details { display: grid; grid-template-columns: minmax(0, 1fr) minmax(220px, .8fr) auto; align-items: center; gap: 18px; padding: 14px 18px; border-top: 1px solid var(--line); background: color-mix(in srgb, var(--surface-2) 42%, var(--surface)); }
.pp-weekly-h2h-heading { display: flex; flex-wrap: wrap; align-items: baseline; gap: 8px; margin-bottom: 8px; }
.pp-weekly-h2h-heading strong { color: var(--ink); font-size: 12px; }
.pp-weekly-h2h-heading span { color: var(--muted); font-size: 10px; }
.pp-weekly-h2h-stats { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); gap: 10px; }
.pp-weekly-h2h-stats > div { display: grid; gap: 2px; min-width: 0; }
.pp-weekly-h2h-stats > div:nth-child(2) { text-align: center; }
.pp-weekly-h2h-stats > div:last-child { text-align: right; }
.pp-weekly-h2h-stats span { overflow: hidden; color: var(--muted); font-size: 10px; text-overflow: ellipsis; white-space: nowrap; }
.pp-weekly-h2h-stats strong { color: var(--ink); font-size: 12px; font-weight: 700; font-variant-numeric: tabular-nums; }
.pp-weekly-forecast-copy { margin: 0 0 5px; color: var(--muted); font-size: 10px; }
.pp-weekly-forecast-copy strong { color: var(--ink); }
.pp-weekly-link div[data-testid="stButton"] button { min-height: 30px; padding: 0; border: 0; background: transparent; color: var(--accent); font-size: 11px; font-weight: 650; }
.pp-weekly-link div[data-testid="stButton"] button:hover { text-decoration: underline; color: var(--accent); }
.pp-weekly-score-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.pp-weekly-score-card { position: relative; min-width: 0; padding: 12px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
.pp-weekly-score-meta { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 3px 8px; color: var(--muted); font-size: 10px; }
.pp-weekly-score-league { display: flex; align-items: center; gap: 6px; min-width: 0; color: var(--ink); font-weight: 700; }
.pp-weekly-score-league img { flex: 0 0 14px; width: 14px; height: 14px; object-fit: contain; }
.pp-weekly-score-meta time { grid-column: 1; grid-row: 2; text-align: left; white-space: nowrap; }
.pp-weekly-score-prob { grid-column: 2; grid-row: 1 / span 2; display: grid; justify-items: end; gap: 1px; }
.pp-weekly-score-prob small { font-size: 9px; }
.pp-weekly-score-prob strong { color: var(--accent); font-size: 13px; font-variant-numeric: tabular-nums; }
.pp-weekly-score-match { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 9px; min-height: 70px; }
.pp-weekly-score-team { display: grid; justify-items: center; gap: 6px; min-width: 0; text-align: center; }
.pp-weekly-score-team strong { overflow: hidden; max-width: 100%; color: var(--ink); font-size: 12px; font-weight: 650; text-overflow: ellipsis; white-space: nowrap; }
.pp-weekly-score-box { padding: 5px 11px; border: 1px solid var(--accent); border-radius: 8px; background: var(--surface-2); color: var(--ink); font-size: 18px; font-weight: 750; font-variant-numeric: tabular-nums; white-space: nowrap; }
.pp-weekly-alts { padding-top: 8px; border-top: 1px solid var(--line); color: var(--muted); font-size: 10px; }

/* ---- results page ---- */
.pp-results-title { display: flex; align-items: center; gap: 13px; }
.pp-results-title svg { flex: 0 0 34px; width: 34px; height: 34px; fill: var(--hit); }
.pp-results-title h1 { margin: 0; color: var(--ink); font-size: 25px; font-weight: 750; letter-spacing: -.04em; }
.pp-results-title p { margin-top: 2px; color: var(--muted); font-size: 13px; }
.pp-results-kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin: 4px 0 24px; }
.pp-results-kpi { display: flex; align-items: center; gap: 14px; min-width: 0; min-height: 116px; padding: 16px; border: 1px solid var(--line); border-radius: 16px; background: var(--surface); }
.pp-results-kpi svg { flex: 0 0 30px; width: 30px; height: 30px; fill: none; stroke: currentColor; stroke-linecap: round; stroke-linejoin: round; stroke-width: 2; }
.pp-results-kpi > div { display: grid; min-width: 0; }
.pp-results-kpi strong { color: var(--ink); font-size: 27px; font-weight: 750; font-variant-numeric: tabular-nums; line-height: 1.15; }
.pp-results-kpi span { margin-top: 5px; color: var(--muted); font-size: 12px; }
.pp-results-kpi small { margin-top: 4px; font-size: 10px; font-weight: 650; }
.pp-results-trophy { color: #f4c542; fill: #f4c542 !important; stroke: none !important; }
.pp-results-hit { color: var(--hit); fill: var(--hit) !important; }
.pp-results-hit path { stroke: var(--surface); }
.pp-results-miss { color: var(--miss); stroke-width: 3 !important; }
.pp-results-trend-icon { color: var(--hit); }
.pp-results-positive { color: var(--hit) !important; }
.pp-results-negative { color: var(--miss) !important; }
.pp-results-charts { display: grid; grid-template-columns: minmax(0, 1.85fr) minmax(280px, 1fr); gap: 16px; }
.pp-results-panel { min-width: 0; min-height: 330px; padding: 18px; border: 1px solid var(--line); border-radius: 16px; background: var(--surface); }
.pp-results-panel h2 { margin: 0; color: var(--ink); font-size: 15px; font-weight: 700; }
.pp-results-chart-heading { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 12px; }
.pp-results-legend { display: flex; flex-wrap: wrap; gap: 14px; color: var(--muted); font-size: 11px; }
.pp-results-legend span { display: inline-flex; align-items: center; gap: 6px; }
.pp-results-dot { display: inline-block; flex: 0 0 10px; width: 10px; height: 10px; border-radius: 50%; background: var(--hit); }
.pp-results-miss-dot { background: var(--miss); }
.pp-results-target { display: inline-block; width: 18px; border-top: 2px dashed var(--muted); }
.pp-results-svg { display: block; width: 100%; height: auto; overflow: visible; }
.pp-results-grid { stroke: var(--line); stroke-width: 1; }
.pp-results-target-line { stroke: var(--muted); stroke-dasharray: 6 5; stroke-width: 1.5; }
.pp-results-line { fill: none; stroke: var(--hit); stroke-linecap: round; stroke-linejoin: round; stroke-width: 3; }
.pp-results-point { fill: var(--surface); stroke: var(--hit); stroke-width: 2.5; }
.pp-results-axis-label { fill: var(--muted); font-family: inherit; font-size: 11px; }
.pp-results-latest { fill: var(--ink); font-family: inherit; font-size: 12px; font-weight: 700; }
.pp-results-breakdown { display: grid; grid-template-columns: minmax(128px, 1fr) minmax(96px, .75fr); align-items: center; gap: 14px; min-height: 245px; }
.pp-results-donut { display: grid; place-items: center; width: min(100%, 178px); aspect-ratio: 1; padding: 16px; border-radius: 50%; }
.pp-results-donut-inner { display: grid; align-content: center; justify-items: center; width: 100%; height: 100%; border-radius: 50%; background: var(--surface); }
.pp-results-donut strong { color: var(--ink); font-size: 23px; font-weight: 750; font-variant-numeric: tabular-nums; }
.pp-results-donut small { color: var(--muted); font-size: 11px; }
.pp-results-breakdown-legend { display: grid; gap: 18px; }
.pp-results-breakdown-legend > div { display: flex; align-items: flex-start; gap: 9px; }
.pp-results-breakdown-legend > div > span { display: grid; gap: 3px; color: var(--muted); font-size: 12px; }
.pp-results-breakdown-legend strong { color: var(--ink); font-size: 12px; font-weight: 650; }
.pp-results-match-section { margin-top: 30px; }
.pp-results-match-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 12px; }
.pp-results-match-head h2 { margin: 0; color: var(--ink); font-size: 17px; font-weight: 700; }
.pp-results-match-head span { color: var(--muted); font-size: 12px; }
.st-key-day-chips { margin-bottom: 14px; }
.st-key-day-chips [data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; gap: 8px; overflow-x: auto; padding-bottom: 4px; scrollbar-width: none; }
.st-key-day-chips [data-testid="stHorizontalBlock"]::-webkit-scrollbar { display: none; }
.st-key-day-chips [data-testid="stColumn"] { width: auto !important; min-width: 0 !important; flex: 0 0 auto !important; }
.st-key-day-chips div[data-testid="stButton"] button { min-height: 44px; padding: 9px 12px; border-radius: 999px; font-size: 12px; white-space: nowrap; }
.pp-result-league { margin-top: 20px; }
.pp-result-league-head { display: flex; align-items: center; gap: 9px; min-height: 46px; border-bottom: 1px solid var(--line); color: var(--ink); font-size: 14px; font-weight: 650; }
.pp-result-league-head img { width: 22px; height: 22px; object-fit: contain; }
.pp-result-league-head .pp-league-name { flex: 1; }
.pp-result-row { display: grid; grid-template-columns: minmax(100px, 1fr) minmax(120px, 1fr) 48px 84px; align-items: center; gap: 12px; min-height: 78px; padding: 10px 0; border-bottom: 1px solid var(--line); }
.pp-result-teams { display: grid; gap: 5px; min-width: 0; }
.pp-result-forecast { display: grid; gap: 3px; min-width: 0; }
.pp-result-forecast > span { color: var(--muted); font-size: 10px; }
.pp-result-score { color: var(--ink); font-size: 16px; font-variant-numeric: tabular-nums; text-align: center; }
.pp-result-badge-cell { text-align: right; }

/* ---- insights page ---- */
.st-key-source-tabs { margin-bottom: 6px; }
.st-key-source-tabs [data-testid="stHorizontalBlock"] { gap: 4px; max-width: 420px; padding: 4px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); }
.st-key-source-tabs div[data-testid="stButton"] button { min-height: 36px; padding: 4px 12px; border: 0; border-radius: 7px; background: transparent; color: var(--muted); font-size: 12px; white-space: nowrap; }
.st-key-source-tabs div[data-testid="stButton"] button[kind="primary"] { background: var(--accent-soft); color: var(--accent); font-weight: 650; }
.pp-insight-intro { margin: 12px 0; color: var(--muted); font-size: 13px; }
.pp-small-sample { margin: 0 0 14px; color: var(--warn); font-size: 12px; }
.pp-panel { min-width: 0; padding: 16px; }
.pp-panel-title { margin: 0 0 4px; color: var(--ink); font-size: 15px; font-weight: 650; }
.pp-panel-caption { margin: 0 0 14px; color: var(--muted); font-size: 12px; }
.pp-chart { display: block; width: 100%; height: auto; overflow: visible; }
.pp-chart-text { fill: var(--muted); font-family: inherit; font-size: 10px; }
.pp-chart-line { stroke: var(--line); stroke-width: 1; }
.pp-chart-accent { fill: var(--accent); }
.pp-chart-point { fill: var(--accent); stroke: var(--surface); stroke-width: 2; }
.pp-threshold-row { display: flex; align-items: center; gap: 12px; }
.pp-threshold-summary { margin: 10px 0 0; color: var(--muted); font-size: 12px; }
.pp-data-table { width: 100%; max-width: 100%; color: var(--ink); font-size: 12px; table-layout: fixed; border-collapse: collapse; }
.pp-data-table th, .pp-data-table td { padding: 10px 8px; border-bottom: 1px solid var(--line); text-align: left; overflow-wrap: anywhere; }
.pp-data-table th { color: var(--muted); font-size: 11px; font-weight: 650; }
.pp-data-table td:last-child, .pp-data-table th:last-child { text-align: right; font-variant-numeric: tabular-nums; }
.pp-league-stats { display: grid; gap: 1px; border: 1px solid var(--line); background: var(--line); }
.pp-league-stat { display: flex; justify-content: space-between; gap: 12px; padding: 9px 10px; background: var(--surface); color: var(--ink); font-size: 12px; }
.pp-league-stat strong { font-variant-numeric: tabular-nums; }
.pp-tracker-note { margin: 10px 0 0; color: var(--muted); font-size: 12px; }
.pp-tracker-note strong { color: var(--ink); }
.pp-footer { margin-top: 48px; padding-top: 14px; border-top: 1px solid var(--line); color: var(--muted); font-size: 11px; }

@media (max-width: 760px) {
  [data-testid="stMainBlockContainer"] { padding: 10px 16px 28px; }
  .pp-matchday-hero { gap: 8px; margin-bottom: 10px; padding: 10px 12px; border-radius: 12px; }
  .pp-matchday-main { gap: 10px; }
  .pp-matchday-icon { flex-basis: 34px; width: 34px; height: 34px; border-radius: 10px; }
  .pp-matchday-title { font-size: 15px; }
  .pp-matchday-stat { min-width: 48px; padding: 0 8px; }
  .pp-matchday-stat strong { font-size: 15px; }
  .pp-matchday-stat span { font-size: 9px; }
  .pp-row-grid { grid-template-columns: 48px minmax(88px, 1fr) minmax(98px, 40%) 16px; gap: 7px; min-height: 76px; }
  .pp-team-name { font-size: 12px; }
  .pp-badge { flex-basis: 22px; width: 22px; height: 22px; }
  .pp-prob-labels { font-size: 9px; }
  .pp-row-time, .pp-row-time strong { font-size: 10px; }
  .pp-row-time strong { font-size: 12px; }
  .pp-row-expanded { padding-left: 55px; }
  .pp-results-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }
  .pp-results-kpi { gap: 9px; min-height: 92px; padding: 11px; border-radius: 12px; }
  .pp-results-kpi svg { flex-basis: 24px; width: 24px; height: 24px; }
  .pp-results-kpi strong { font-size: 21px; }
  .pp-results-kpi span { font-size: 10px; }
  .pp-results-charts { grid-template-columns: minmax(0, 1fr); gap: 10px; }
  .pp-results-panel { min-height: 0; padding: 14px; border-radius: 12px; }
  .pp-results-breakdown { grid-template-columns: 150px minmax(0, 1fr); min-height: 190px; }
  .pp-results-donut { width: 140px; padding: 13px; }
  .pp-results-donut strong { font-size: 20px; }
  .pp-weekly-header { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
  .pp-weekly-title { font-size: 21px; }
  .pp-weekly-metrics { grid-template-columns: minmax(0, 1fr); gap: 9px; }
  .pp-weekly-metric { min-height: 72px; padding: 11px; border-radius: 12px; }
  .pp-weekly-metric-value { font-size: 18px; }
  .pp-weekly-table-head { display: none; }
  .pp-weekly-row-summary { grid-template-columns: minmax(0, 1fr) auto; grid-template-areas: "match chevron" "date prediction" "probability probability"; gap: 8px 10px; padding: 12px; }
  .pp-weekly-date-cell { grid-area: date; font-size: 10px; }
  .pp-weekly-match-teams { grid-area: match; gap: 6px; }
  .pp-weekly-team { gap: 5px; }
  .pp-weekly-team strong { font-size: 10px; }
  .pp-weekly-vs { font-size: 9px; }
  .pp-weekly-prediction { grid-area: prediction; justify-self: end; padding: 4px 8px; font-size: 10px; }
  .pp-weekly-probability { grid-area: probability; justify-self: start; font-size: 13px; }
  .pp-weekly-chevron { grid-area: chevron; }
  .pp-weekly-row-details { grid-template-columns: minmax(0, 1fr); gap: 14px; padding: 12px; }
  .pp-weekly-h2h-stats { gap: 7px; }
  .pp-weekly-score-grid { grid-template-columns: minmax(0, 1fr); }
  .pp-ai-panel { padding: 13px 14px; }
  .pp-ai-evidence-row { grid-template-columns: minmax(0, 1fr); gap: 1px; padding: 7px 0; }
  .pp-ai-board-head, .pp-ai-board-row { grid-template-columns: 52px repeat(3, minmax(0, 1fr)); gap: 9px; }
  .pp-ai-pct { font-size: 15px; }
  .pp-ai-board-row:not(.pp-ai-board-row-final) .pp-ai-pct { font-size: 12.5px; }
  .pp-ai-pick-tag { position: static; justify-self: start; }
  .pp-ai-factor-cols { grid-template-columns: 1fr; }
  .pp-two-column { grid-template-columns: minmax(0, 1fr); }
  .pp-key-figures { grid-template-columns: minmax(0, 1fr); }
  .pp-expected-value { font-size: 26px; }
  .pp-ladder-row { grid-template-columns: 62px minmax(40px, 1fr) 42px; grid-template-areas: "label bar value" ". under under"; row-gap: 2px; }
  .pp-ladder-label { grid-area: label; }
  .pp-ladder-row .pp-thin-bar { grid-area: bar; }
  .pp-ladder-value { grid-area: value; }
  .pp-ladder-under { grid-area: under; text-align: left; }
  .pp-score-grid { font-size: 9px; }
  .pp-score-grid td { height: 22px; }
  .pp-card-row-5 { grid-template-columns: minmax(0, 1fr) repeat(2, minmax(0, 1fr)); font-size: 10px; }
  .pp-h2h-meeting { grid-template-columns: 78px minmax(0, 1fr) 48px; font-size: 10px; }
  .pp-result-row { grid-template-columns: minmax(86px, 1fr) minmax(95px, 1fr) 40px; gap: 7px; }
  .pp-result-row > :last-child { grid-column: 2 / -1; justify-self: end; }
  .pp-result-score { grid-column: 1; grid-row: 2; justify-self: start; font-size: 13px; }
}
"""


def _styles() -> None:
    theme = st.session_state.get("theme", "dark")
    if theme == "light":
        colors = (
            "--bg: #f4f5f7; --surface: #ffffff; --surface-2: #eceef2; --line: #e2e5ea; "
            "--ink: #1c2330; --muted: #4f5a6d; --accent: #2750e6; --accent-soft: #e6ecfd; "
            "--hit: #12804a; --miss: #c93a3a; --warn: #8a5a00; "
            "--shadow: 0 8px 24px #17203312;"
        )
    else:
        colors = (
            "--bg: #0e1116; --surface: #151a21; --surface-2: #1c222b; --line: #303844; "
            "--ink: #e8ecf2; --muted: #b0bac9; --accent: #7fa2ff; --accent-soft: #1b2540; "
            "--hit: #4cc38a; --miss: #ff7b72; --warn: #e3b341; "
            "--shadow: 0 8px 24px #00000030;"
        )
    fonts = "@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400..800&display=swap');"
    theme_block = f":root {{ color-scheme: {theme}; {colors} }}"
    st.markdown(
        f"<style>{fonts}{theme_block}{CSS_BODY}</style>",
        unsafe_allow_html=True,
    )


def _initial_state() -> None:
    defaults = {
        "page": "Matches",
        "match_date": datetime.now(timezone.utc).date(),
        "selected_league": "all",
        "selected_match_id": None,
        "weekly_league_filter": "all",
        "results_date": None,
        "insights_source": "live",
        "theme": "dark",
        "ai_section": "Verdict",
        "team_side": "home",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _set_page(page: str) -> None:
    st.session_state.page = page


def _set_date(day: date) -> None:
    st.session_state.match_date = day
    st.session_state.selected_match_id = None
    st.session_state.ai_section = "Verdict"
    st.session_state.team_side = "home"


def _toggle_theme() -> None:
    st.session_state.theme = "light" if st.session_state.theme == "dark" else "dark"


def _next_fixture_label() -> tuple[str | None, str | None]:
    """The date and human label of the next upcoming kickoff, for empty states."""
    today = datetime.now(timezone.utc).date()
    for fixture in load_upcoming():
        day = _parse_kickoff(fixture["kickoff_utc"]).date()
        if day >= today:
            return day.isoformat(), f"{day:%A} {day.day} {day:%B}"
    return None, None


def _render_sidebar() -> None:
    with st.sidebar:
        st.markdown('<div class="pp-brand">PitchProb</div>', unsafe_allow_html=True)
        for page, icon in (("Matches", "▦"), ("This week", "◷"), ("Results", "▤"), ("Insights", "▥")):
            st.button(
                f"{icon}   {page}",
                key=f"nav-{page}",
                type="primary" if st.session_state.page == page else "secondary",
                use_container_width=True,
                on_click=_set_page,
                args=(page,),
            )
        st.markdown('<div class="pp-rail-note">Statistical estimates.</div>', unsafe_allow_html=True)


def _render_header() -> None:
    with st.container(key="app-header"):
        brand, actions = st.columns([1, 0.35], vertical_alignment="center")
        with brand:
            st.markdown(
                '<div class="pp-header"><div><div class="pp-header-brand">PitchProb</div>'
                '<div class="pp-header-copy">Statistical forecasts. A clear record.</div></div></div>',
                unsafe_allow_html=True,
            )
        with actions:
            time_col, theme_col = st.columns([1, 0.35], vertical_alignment="center")
            time_col.markdown('<div class="pp-time" style="text-align:right">Times in UTC</div>', unsafe_allow_html=True)
            theme_col.button(
                "☾" if st.session_state.theme == "dark" else "☀",
                key="theme-toggle",
                help="Switch color theme",
                on_click=_toggle_theme,
            )


def _day_label(day: date, today: date) -> str:
    if day == today:
        return "Today"
    if day == today + timedelta(days=1):
        return "Tomorrow"
    return day.strftime("%a")


def _flag_text(flag: dict) -> str:
    if flag.get("type") == "cl_ahead":
        return f"Champions League in {flag['days']} days"
    return f"{flag.get('type', '').replace('_', ' ')} in {flag['days']} days"


def _render_date_strip(selected: date) -> None:
    today = datetime.now(timezone.utc).date()
    strip_start = selected if selected < today else today
    availability = {
        item["date"]: item["total"] for item in load_date_availability(strip_start.isoformat())
    }
    with st.container(key="date-strip"):
        arrow_prev, *_chip_cols, arrow_next = st.columns([0.5] + [1] * 7 + [0.5])
        with arrow_prev:
            with st.container(key="date-arrow-prev"):
                st.button("‹", key="date-prev", help="Previous day", on_click=_set_date,
                          args=(selected - timedelta(days=1),))
        for column, offset in zip(_chip_cols, range(7)):
            day = strip_start + timedelta(days=offset)
            is_selected = day == selected
            total = availability.get(day.isoformat(), 0)
            chip_classes = ["pp-date-chip"]
            if is_selected:
                chip_classes.append("pp-date-chip-sel")
            if total == 0:
                chip_classes.append("pp-date-chip-empty")
            dot = '<span class="pp-date-dot" aria-label="fixtures on this day"></span>' if total else ""
            with column:
                with st.container(key=f"date-chip-{day.isoformat()}"):
                    with st.container(key=f"pp-overlay-date-{day.isoformat()}"):
                        st.button(
                            f"Show fixtures for {day.isoformat()}",
                            key=f"date-btn-{day.isoformat()}",
                            type="primary" if is_selected else "secondary",
                            on_click=_set_date,
                            args=(day,),
                        )
                    st.markdown(
                        f'<div class="{" ".join(chip_classes)}">'
                        f'<span class="pp-date-label">{_esc(_day_label(day, today))}</span>'
                        f'<span class="pp-date-value">{day:%b} {day.day}</span>{dot}</div>',
                        unsafe_allow_html=True,
                    )
        with arrow_next:
            with st.container(key="date-arrow-next"):
                st.button("›", key="date-next", help="Next day", on_click=_set_date,
                          args=(selected + timedelta(days=1),))


def _render_league_strip(fixtures: list[dict]) -> None:
    counts: dict[str, int] = {}
    for fixture in fixtures:
        counts[fixture["league"]] = counts.get(fixture["league"], 0) + 1
    choices = [("all", "All", len(fixtures), None)]
    choices.extend(
        (code, league["name"], counts.get(code, 0), league.get("emblem_url"))
        for code, league in LEAGUES.items()
    )
    selected = st.session_state.selected_league
    with st.container(key="league-strip"):
        columns = st.columns(len(choices))
        for (code, name, count, emblem_url), column in zip(choices, columns):
            chip_classes = ["pp-league-chip"]
            if selected == code:
                chip_classes.append("pp-league-chip-sel")
            if count == 0:
                chip_classes.append("pp-league-chip-empty")
            icon = (
                f'<img src="{_esc(emblem_url)}" alt="">' if emblem_url
                else ('<svg viewBox="0 0 24 24" width="19" height="19" aria-hidden="true" '
                      'style="fill:none;stroke:currentColor;stroke-width:1.6">'
                      '<circle cx="12" cy="12" r="9"/><path d="m12 7 3 2-1 4h-4l-1-4 3-2zm-6 2 4 2'
                      'm8 0 4-2m-9 7 2 4m7-4-2 4"/></svg>')
                if code == "all" else ""
            )
            with column:
                with st.container(key=f"league-chip-{code}"):
                    with st.container(key=f"pp-overlay-league-{code}"):
                        st.button(
                            f"Filter matches by {name}",
                            key=f"league-btn-{code}",
                            type="primary" if selected == code else "secondary",
                            on_click=lambda picked=code: setattr(st.session_state, "selected_league", picked),
                        )
                    st.markdown(
                        f'<div class="{" ".join(chip_classes)}">{icon}'
                        f'<span class="pp-league-chip-name">{_esc(name)}</span>'
                        f'<span class="pp-chip-count">{count}</span></div>',
                        unsafe_allow_html=True,
                    )


def _render_match_row(match: dict, selected: bool) -> None:
    kickoff = _parse_kickoff(match["kickoff_utc"])
    result = match.get("result")
    if result:
        time_main, time_sub = f"{result['home_goals']}–{result['away_goals']}", "Full time"
    else:
        time_main, time_sub = f"{kickoff:%H:%M}", f"{kickoff:%b} {kickoff.day}"
    flags = "".join(
        f'<span class="pp-flag-chip">{_esc(_flag_text(flag))}</span>' for flag in match.get("flags", [])
    )
    forecast = match.get("forecast")
    if match.get("pick_hit") is not None:
        forecast_extra = (
            f'<span class="pp-result-badge {"hit" if match["pick_hit"] else "miss"}">'
            f'{"✓" if match["pick_hit"] else "✕"} '
            f'{"Pick right" if match["pick_hit"] else "Pick missed"}</span>'
        )
    elif forecast and not result:
        forecast_extra = f'<span class="pp-pick-text">Pick: {_esc(OUTCOME_NAMES[forecast["pick"]])}</span>'
    else:
        forecast_extra = ""
    bar = _prob_bar(forecast, outcome=result["outcome"] if result else None)
    expanded = ""
    if selected:
        if forecast:
            expanded = (
                '<div class="pp-row-expanded"><div class="pp-quick-stats">'
                f'<span>Expected goals <strong>{_number(forecast.get("xg_home"), 1)}–{_number(forecast.get("xg_away"), 1)}</strong></span>'
                f'<span>Over 2.5 <strong>{_pct(forecast.get("p_over25"))}</strong></span>'
                f'<span>Both teams to score <strong>{_pct(forecast.get("p_btts"))}</strong></span>'
                '</div></div>'
            )
        else:
            expanded = (
                f'<div class="pp-row-expanded"><p>{_esc(match.get("note") or "Forecast not available for this match.")}</p></div>'
            )
    with st.container(key=f"match-row-{match['id']}"):
        with st.container(key=f"pp-overlay-row-{match['id']}"):
            st.button(
                f"Show {match['home']} versus {match['away']} match details",
                key=f"select-match-{match['id']}",
                type="primary" if selected else "secondary",
                help="Show match details",
                on_click=lambda picked=match["id"]: setattr(st.session_state, "selected_match_id", picked),
            )
        st.markdown(
        f'<div class="pp-match-row"><div class="pp-row-grid">'
        f'<span class="pp-row-time"><strong>{_esc(time_main)}</strong><span>{_esc(time_sub)}</span></span>'
        f'<span class="pp-teams">'
        f'<span class="pp-team-line">{_badge(match["home"], match.get("home_crest"))}<span class="pp-team-name">{_esc(match["home"])}</span></span>'
        f'<span class="pp-team-line">{_badge(match["away"], match.get("away_crest"))}<span class="pp-team-name">{_esc(match["away"])}</span></span>'
        f'{flags}</span>'
        f'<div>{bar}{forecast_extra}</div>'
        f'<span class="pp-row-chevron"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="2" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></span>'
        f'</div>{expanded}</div>',
        unsafe_allow_html=True,
    )


def _render_matches() -> None:
    selected_day = st.session_state.match_date
    today = datetime.now(timezone.utc).date()
    data = load_dashboard(selected_day.isoformat())
    matches = data["matches"]
    selected_league = st.session_state.selected_league
    visible = [
        item for item in matches
        if selected_league == "all" or item["league"] == selected_league
    ]
    groups = []
    for code in LEAGUES:
        league_matches = [item for item in visible if item["league"] == code]
        if league_matches:
            groups.append((code, league_matches))

    # Matchday hero
    eyebrow = "TODAY" if selected_day == today else "MATCHDAY"
    formatted_date = f"{selected_day:%A}, {selected_day.day} {selected_day:%B} {selected_day.year}"
    competition_count = len(groups)
    st.markdown(
        f'<section class="pp-matchday-hero" aria-label="Matchday summary">'
        f'<div class="pp-matchday-main">'
        f'<span class="pp-matchday-icon" aria-hidden="true"><svg viewBox="0 0 24 24">'
        f'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M8 3v4m8-4v4M3 11h18"/></svg></span>'
        f'<div><p class="pp-matchday-eyebrow">{eyebrow}</p>'
        f'<h1 class="pp-matchday-title">Matches</h1>'
        f'<p class="pp-matchday-date">{_esc(formatted_date)}</p></div></div>'
        f'<div class="pp-matchday-stats" aria-label="{len(visible)} matches across {competition_count} competitions">'
        f'<div class="pp-matchday-stat"><strong>{len(visible)}</strong><span>Matches</span></div>'
        f'<div class="pp-matchday-stat"><strong>{competition_count}</strong>'
        f'<span>{"Competition" if competition_count == 1 else "Competitions"}</span></div>'
        f'</div></section>',
        unsafe_allow_html=True,
    )
    _render_date_strip(selected_day)
    _render_league_strip(matches)
    list_col, detail_col = st.columns([13, 7], gap="large")
    with list_col:
        updated_times = [
            datetime.fromisoformat(item["updated_at"].replace("Z", "+00:00"))
            for item in matches
            if item.get("updated_at")
        ]
        stale_message = None
        if updated_times:
            stale_minutes = int((datetime.now(timezone.utc) - max(updated_times)).total_seconds() // 60)
            if stale_minutes > 10:
                stale_message = (
                    f"Updated {stale_minutes} min ago" if stale_minutes < 60
                    else f"Updated {stale_minutes // 60} hr ago"
                )
        head_caption = stale_message or f"{len(visible)} {'match' if len(visible) == 1 else 'matches'}"
        st.markdown(
            f'<div class="pp-list-head"><h2>Fixtures</h2><span>{_esc(head_caption)}</span></div>',
            unsafe_allow_html=True,
        )
        if not groups:
            next_date, next_label = _next_fixture_label()
            st.markdown(
                '<div class="pp-empty-box"><strong>No matches on this day.</strong>'
                + (f"<span>The next fixtures are on {_esc(next_label)}.</span>" if next_label else "")
                + "</div>",
                unsafe_allow_html=True,
            )
            if next_date:
                with st.container(key="goto-next"):
                    st.button(
                        f"Go to {next_label}",
                        key="goto-next-btn",
                        type="primary",
                        on_click=_set_date,
                        args=(date.fromisoformat(next_date),),
                    )
        for code, league_matches in groups:
            emblem = LEAGUES[code].get("emblem_url")
            emblem_img = f'<img src="{_esc(emblem)}" alt="">' if emblem else ""
            st.markdown(
                f'<div class="pp-league-head">{emblem_img}'
                f'<span class="pp-league-name">{_esc(LEAGUES[code]["name"])}</span>'
                f'<span class="pp-league-count">{len(league_matches)}</span>'
                f'<span class="pp-chev"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                f'stroke-width="2" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></span></div>',
                unsafe_allow_html=True,
            )
            for fixture in league_matches:
                _render_match_row(fixture, st.session_state.selected_match_id == fixture["id"])
    with detail_col:
        selected = next(
            (item for item in visible if item["id"] == st.session_state.selected_match_id), None)
        if selected is None:
            _, next_label = _next_fixture_label()
            st.markdown(
                '<div class="pp-detail-placeholder"><p class="pp-placeholder-title">Match details</p>'
                '<p>Select a fixture to see its match details here.</p>'
                + (f"<p>Next kickoff: {_esc(next_label)}.</p>" if next_label else "")
                + "</div>",
                unsafe_allow_html=True,
            )
        else:
            _render_match_detail(selected["id"])


def _score_grid_html(grid: list[list[float]]) -> str:
    if not grid:
        return ""
    size = len(grid)
    flat = [value for row in grid for value in row]
    max_value = max(flat + [0.0001])
    top_cells = {
        f"{index // size}-{index % size}"
        for index, _ in sorted(enumerate(flat), key=lambda item: item[1], reverse=True)[:3]
    }
    head = "".join(f"<th>{column}</th>" for column in range(size))
    rows = []
    for row_index, row in enumerate(grid):
        cells = []
        for column_index, value in enumerate(row):
            key = f"{row_index}-{column_index}"
            intensity = round(value / max_value * 70, 1)
            cell_class = " pp-score-cell-top" if key in top_cells else ""
            text = f"{value * 100:.1f}" if value >= 0.01 else ""
            cells.append(
                f'<td class="{cell_class.strip()}" style="background:color-mix(in srgb, var(--accent) '
                f'{intensity}%, var(--surface))" title="{row_index}-{column_index}: {value * 100:.1f}%">'
                f'<span class="pp-score-cell-value">{text}</span></td>'
            )
        rows.append(f'<tr><th>{row_index}</th>{"".join(cells)}</tr>')
    return (
        '<table class="pp-score-grid"><caption>Correct-score probabilities. Rows are home goals, '
        f'columns are away goals.</caption><thead><tr><th>Home \\ Away</th>{head}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table>'
    )


def _render_overview_tab(details: dict) -> None:
    forecast = details.get("forecast")
    st.markdown('<h2 class="pp-section-title">Forecast overview</h2>', unsafe_allow_html=True)
    if not forecast:
        st.markdown(
            f'<p class="pp-muted">{_esc(details.get("note") or "No forecast available for this match.")}</p>',
            unsafe_allow_html=True,
        )
        return
    goals = details["goals"]
    home_name, away_name = details["home"]["name"], details["away"]["name"]
    st.markdown(
        f'<div class="pp-outcome-bar">{_prob_bar(forecast, names=(home_name, "Draw", away_name))}</div>',
        unsafe_allow_html=True,
    )
    figures = (
        f'<div class="pp-key-figure"><span class="pp-stat-label">Expected goals</span>'
        f'<strong class="pp-key-figure-value">{_number(goals.get("exp_home"))} – {_number(goals.get("exp_away"))}</strong>'
        f'<span class="pp-key-figure-note">total {_number(goals.get("exp_total"))}</span>'
        f'{_validation_badge(details.get("validation", {}).get("1x2"))}</div>'
        f'<div class="pp-key-figure"><span class="pp-stat-label">Over 1.5 goals</span>'
        f'<strong class="pp-key-figure-value">{_pct(forecast.get("over15"))}</strong>'
        f'{_validation_badge(details.get("validation", {}).get("over15"))}</div>'
        f'<div class="pp-key-figure"><span class="pp-stat-label">Over 2.5 goals</span>'
        f'<strong class="pp-key-figure-value">{_pct(forecast.get("p_over25"))}</strong>'
        f'{_validation_badge(details.get("validation", {}).get("over25"))}</div>'
        f'<div class="pp-key-figure"><span class="pp-stat-label">Both teams to score</span>'
        f'<strong class="pp-key-figure-value">{_pct(forecast.get("p_btts"))}</strong>'
        f'{_validation_badge(details.get("validation", {}).get("btts"))}</div>'
    )
    st.markdown(f'<div class="pp-key-figures">{figures}</div>', unsafe_allow_html=True)


def _render_goals_tab(details: dict) -> None:
    forecast = details.get("forecast")
    goals = details["goals"]
    st.markdown('<h2 class="pp-section-title">Goals</h2>', unsafe_allow_html=True)
    if not forecast or not goals.get("over", {}).get("2.5"):
        st.markdown('<p class="pp-muted">Goal probabilities are not available for this match.</p>',
                    unsafe_allow_html=True)
        return
    home_name, away_name = details["home"]["name"], details["away"]["name"]
    st.markdown(
        f'<div class="pp-expected">'
        f'<div class="pp-expected-side"><span class="pp-stat-label">{_esc(home_name)}</span>'
        f'<strong class="pp-expected-value">{_number(goals.get("exp_home"))}</strong></div>'
        f'<span class="pp-expected-total">total {_number(goals.get("exp_total"))}</span>'
        f'<div class="pp-expected-side"><span class="pp-stat-label">{_esc(away_name)}</span>'
        f'<strong class="pp-expected-value">{_number(goals.get("exp_away"))}</strong></div></div>',
        unsafe_allow_html=True,
    )
    st.markdown('<h3 class="pp-subtitle">Over and under</h3>', unsafe_allow_html=True)
    rows = []
    for line in ("0.5", "1.5", "2.5", "3.5", "4.5"):
        over = goals["over"].get(line)
        if over is None:
            continue
        highlight = line in ("1.5", "2.5")
        rows.append(
            f'<div class="pp-ladder-row{" pp-ladder-row-hl" if highlight else ""}">'
            f'<span class="pp-ladder-label">Over {line}</span>'
            f'<span class="pp-thin-bar{" pp-thin-bar-hl" if highlight else ""}">'
            f'<span style="width:{max(0, min(1, over)) * 100:.2f}%"></span></span>'
            f'<span class="pp-ladder-value">{round(over * 100)}%</span>'
            f'<span class="pp-ladder-under">{round((1 - over) * 100)}% under</span></div>'
        )
    st.markdown(f'<div class="pp-ladder">{"".join(rows)}</div>', unsafe_allow_html=True)
    st.markdown('<h3 class="pp-subtitle">Both teams to score</h3>', unsafe_allow_html=True)
    btts = goals.get("btts")
    st.markdown(
        f'<div class="pp-stat-bar"><div class="pp-stat-bar-label"><span>Both teams score</span>'
        f'<strong>{_pct(btts)}</strong></div>'
        f'<div class="pp-progress"><span style="width:{(btts or 0) * 100:.2f}%"></span></div></div>'
        '<p class="pp-plain-explain">From the model&rsquo;s scoreline probabilities.</p>',
        unsafe_allow_html=True,
    )


def _render_score_tab(details: dict) -> None:
    scores = details["correct_score"]
    st.markdown('<h2 class="pp-section-title">Correct score</h2>', unsafe_allow_html=True)
    if not scores.get("top"):
        st.markdown('<p class="pp-muted">Correct-score probabilities are not available for this match.</p>',
                    unsafe_allow_html=True)
        return
    st.markdown('<h3 class="pp-subtitle">Most likely scores</h3>', unsafe_allow_html=True)
    rows = "".join(
        f'<div class="pp-score-row"><span class="pp-score-name">{_esc(score["score"])}</span>'
        f'<span class="pp-thin-bar"><span style="width:{max(0, min(1, score["p"])) * 100:.2f}%"></span></span>'
        f'<span class="pp-score-value">{round(score["p"] * 100)}%</span></div>'
        for score in scores["top"][:5]
    )
    st.markdown(f'<div class="pp-score-list">{rows}</div>', unsafe_allow_html=True)
    if scores.get("grid"):
        st.markdown('<h3 class="pp-subtitle">Score table</h3>', unsafe_allow_html=True)
        st.markdown(_score_grid_html(scores["grid"]), unsafe_allow_html=True)
        if scores.get("grid_other") is not None:
            st.markdown(f'<p class="pp-grid-note">Other scores: {scores["grid_other"] * 100:.1f}%</p>',
                        unsafe_allow_html=True)
    st.markdown(f'<div class="pp-badge-row">{_validation_badge(details.get("validation", {}).get("correct_score"))}</div>',
                unsafe_allow_html=True)
    if scores["top"][0]["p"] < 0.2:
        st.markdown('<p class="pp-plain-explain">No score is likely: even the top one is below 20%.</p>',
                    unsafe_allow_html=True)


def _render_corners_tab(details: dict) -> None:
    corners = details["corners"]
    st.markdown('<h2 class="pp-section-title">Corners</h2>', unsafe_allow_html=True)
    if not corners.get("available"):
        reason = corners.get("reason") or "Corner data is not available for this competition."
        st.markdown(f'<div class="pp-calm-empty"><p class="pp-muted">{_esc(reason)}</p></div>',
                    unsafe_allow_html=True)
        return
    home_name, away_name = details["home"]["name"], details["away"]["name"]
    expected = corners.get("expected")
    if expected:
        st.markdown('<h3 class="pp-subtitle">Expected corners</h3>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="pp-expected">'
            f'<div class="pp-expected-side"><span class="pp-stat-label">{_esc(home_name)}</span>'
            f'<strong class="pp-expected-value">{_number(expected.get("home"), 1)}</strong></div>'
            f'<span class="pp-expected-total">total {_number(expected.get("total"), 1)}</span>'
            f'<div class="pp-expected-side"><span class="pp-stat-label">{_esc(away_name)}</span>'
            f'<strong class="pp-expected-value">{_number(expected.get("away"), 1)}</strong></div></div>',
            unsafe_allow_html=True,
        )
    total_over = corners.get("total_over")
    if total_over:
        st.markdown('<h3 class="pp-subtitle">Total corners</h3>', unsafe_allow_html=True)
        chips = "".join(
            f'<span class="pp-corner-chip">Over {_esc(line)} <strong>{round(probability * 100)}%</strong></span>'
            for line, probability in sorted(total_over.items(), key=lambda item: float(item[0]))
        )
        st.markdown(f'<div class="pp-chip-row">{chips}</div>', unsafe_allow_html=True)
    team_over = corners.get("team_over")
    if team_over:
        st.markdown('<h3 class="pp-subtitle">Each team</h3>', unsafe_allow_html=True)
        columns = st.columns(2)
        for column, (side, team_name) in zip(columns, (("home", home_name), ("away", away_name))):
            rows = "".join(
                f'<div class="pp-corner-team-row"><span>Over {_esc(line)}</span>'
                f'<span class="pp-thin-bar"><span style="width:{max(0, min(1, probability)) * 100:.2f}%"></span></span>'
                f'<strong>{round(probability * 100)}%</strong></div>'
                for line, probability in sorted(team_over[side].items(), key=lambda item: float(item[0]))
            )
            column.markdown(
                f'<div class="pp-corner-side-card"><h4 class="pp-corner-side-title">{_esc(team_name)}</h4>{rows}</div>',
                unsafe_allow_html=True,
            )
    averages = corners.get("season_average")
    if averages:
        rows = ['<div class="pp-card-row pp-card-row-5"><span>Team</span><span>Matches</span>'
                '<span>For</span><span>Against</span><span>Total per match</span></div>']
        for team_name, average in ((home_name, averages.get("home_team")), (away_name, averages.get("away_team"))):
            rows.append(
                f'<div class="pp-card-row pp-card-row-5"><span>{_esc(team_name)}</span>'
                f'<span>{average["matches"] if average else "—"}</span>'
                f'<span>{_number(average.get("corners_for"), 1) if average else "—"}</span>'
                f'<span>{_number(average.get("corners_against"), 1) if average else "—"}</span>'
                f'<span>{_number(average.get("total_per_match"), 1) if average else "—"}</span></div>'
            )
        st.markdown(
            f'<div class="pp-card"><h4 class="pp-card-title">This season: all matches</h4>'
            f'<div class="pp-card-table">{"".join(rows)}</div></div>',
            unsafe_allow_html=True,
        )
    h2h = corners.get("h2h")
    if h2h is not None:
        if h2h.get("meetings", 0):
            meetings = "".join(
                f'<div class="pp-h2h-meeting"><time datetime="{_esc(meeting["date"])}">'
                f'{_esc(_meeting_date(meeting["date"]))}</time>'
                f'<span class="pp-h2h-meeting-teams">{_esc(meeting["home"])} v {_esc(meeting["away"])}</span>'
                f'<span class="pp-h2h-meeting-corners">{_esc(meeting["corners"])}</span></div>'
                for meeting in h2h.get("list", [])
            )
            table = (
                '<div class="pp-card-row pp-card-row-2"><span>Team</span><span>Average corners</span></div>'
                f'<div class="pp-card-row pp-card-row-2"><span>{_esc(home_name)}</span>'
                f'<span>{_number(h2h.get("corners_for_home_team"), 1)}</span></div>'
                f'<div class="pp-card-row pp-card-row-2"><span>{_esc(away_name)}</span>'
                f'<span>{_number(h2h.get("corners_for_away_team"), 1)}</span></div>'
                f'<div class="pp-card-row pp-card-row-2"><span>Total per match</span>'
                f'<span>{_number(h2h.get("total_per_match"), 1)}</span></div>'
            )
            body = f'<div class="pp-h2h-meeting-list">{meetings}</div><div class="pp-card-table">{table}</div>'
        else:
            body = '<p class="pp-muted">No earlier meetings with corner data.</p>'
        st.markdown(
            f'<div class="pp-card pp-card-distinct"><h4 class="pp-card-title">Head-to-head: last 5 meetings</h4>{body}</div>',
            unsafe_allow_html=True,
        )
    st.markdown(f'<div class="pp-badge-row">{_validation_badge(corners.get("validation"))}</div>',
                unsafe_allow_html=True)


def _form_team_markup(name: str, form: list[str]) -> str:
    if not form:
        return (
            f'<div class="pp-form-team"><h3 class="pp-form-team-name">{_esc(name)}</h3>'
            '<span class="pp-form-empty">No recent results on record.</span></div>'
        )
    results = "".join(
        f'<span class="pp-form-result {"pp-form-win" if result == "W" else "pp-form-loss" if result == "L" else ""}" '
        f'title="{"Win" if result == "W" else "Loss" if result == "L" else "Draw"}">{_esc(result)}</span>'
        for result in form
    )
    return (
        f'<div class="pp-form-team"><h3 class="pp-form-team-name">{_esc(name)}</h3>'
        f'<div class="pp-form-results" role="img" aria-label="{_esc(name)} recent form: {_esc(", ".join(form))}">'
        f'{results}</div><span class="pp-form-sequence">{_esc("-".join(form))}</span></div>'
    )


def _h2h_groups_markup(context: dict, details: dict) -> str:
    meetings = context.get("h2h") or []
    if not meetings:
        return '<p class="pp-muted">No previous meetings on record.</p>'
    competition = details["competition"]
    grouped: dict[str, list[dict]] = {}
    for meeting in meetings:
        grouped.setdefault(meeting.get("season", ""), []).append(meeting)
    groups = []
    for season, season_meetings in grouped.items():
        cards = []
        for meeting in season_meetings:
            home_is_fixture = meeting["home"] == details["home"]["name"]
            away_is_fixture = meeting["away"] == details["home"]["name"]
            home_crest = details["home"]["badge_url"] if home_is_fixture else details["away"]["badge_url"]
            away_crest = details["home"]["badge_url"] if away_is_fixture else details["away"]["badge_url"]
            goals = meeting["score"].split("-")
            cards.append(
                f'<article class="pp-h2h-card"><div class="pp-h2h-date">'
                f'<time datetime="{_esc(meeting["date"])}">{_esc(_meeting_date(meeting["date"]))}</time>'
                f'<span>FT</span></div>'
                f'<div class="pp-h2h-teams">'
                f'<div class="pp-h2h-side pp-h2h-home"><span class="pp-h2h-team-name">{_esc(meeting["home"])}</span>'
                f'{_badge(meeting["home"], home_crest, "pp-badge-sm")}</div>'
                f'<div class="pp-h2h-score" aria-label="Final score {_esc(meeting["score"])}">'
                f'<span>{_esc(goals[0].strip())}</span><span>{_esc(goals[1].strip()) if len(goals) > 1 else ""}</span></div>'
                f'<div class="pp-h2h-side pp-h2h-away">{_badge(meeting["away"], away_crest, "pp-badge-sm")}'
                f'<span class="pp-h2h-team-name">{_esc(meeting["away"])}</span></div>'
                f'</div></article>'
            )
        emblem = f'<img src="{_esc(competition.get("emblem_url"))}" alt="">' if competition.get("emblem_url") else ""
        groups.append(
            f'<section class="pp-h2h-group"><div class="pp-h2h-head">{emblem}<div>'
            f'<div class="pp-h2h-league">{_esc(competition["name"])} {_esc(_season_label(season))}</div>'
            f'<div class="pp-h2h-country">{_esc(competition.get("country", ""))}</div></div></div>'
            f'<div class="pp-h2h-list">{"".join(cards)}</div></section>'
        )
    return f'<div class="pp-h2h-groups">{"".join(groups)}</div>'


def _render_form_tab(details: dict) -> None:
    context = details["context"]
    forecast = details.get("forecast") or {}
    avg_goals = (
        f"{_number(context.get('avg_goals_home'), 1)} / {_number(context.get('avg_goals_away'), 1)}"
    )
    btts = _pct(forecast.get("p_btts"))
    over25 = _pct(forecast.get("p_over25"))
    st.markdown('<h2 class="pp-section-title">Form &amp; H2H</h2>', unsafe_allow_html=True)
    st.markdown(
        '<section class="pp-form-panel" aria-label="Recent form and match stats">'
        '<h3 class="pp-form-heading"><svg viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M4 19V11h4v8H4Zm6 0V5h4v14h-4Zm6 0v-6h4v6h-4Z"/></svg>Team form</h3>'
        '<div class="pp-form-teams">'
        f'{_form_team_markup(details["home"]["name"], context.get("form_home") or [])}'
        f'{_form_team_markup(details["away"]["name"], context.get("form_away") or [])}'
        '</div><div class="pp-form-stats">'
        '<div class="pp-form-stat"><svg viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M4 19V11h4v8H4Zm6 0V5h4v14h-4Zm6 0v-6h4v6h-4Z"/></svg>'
        f'<span class="pp-form-stat-copy"><span class="pp-form-stat-label">Avg Goals</span>'
        f'<strong class="pp-form-stat-value">{avg_goals}</strong></span></div>'
        '<div class="pp-form-stat"><svg viewBox="0 0 24 24" aria-hidden="true">'
        '<circle cx="12" cy="12" r="9"/><path d="m8 9 2-2 2 2-1 3-3-1-1-2Zm7-2 2 2-1 3-3-1 1-3 1-1Zm-5 8 3-1 2 2-2 2-3-1v-2Z"/></svg>'
        f'<span class="pp-form-stat-copy"><span class="pp-form-stat-label">BTTS</span>'
        f'<strong class="pp-form-stat-value">{btts}</strong></span></div>'
        '<div class="pp-form-stat"><svg viewBox="0 0 24 24" aria-hidden="true">'
        '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/>'
        '<path d="m12 12 7-7m-3 0h3v3"/></svg>'
        f'<span class="pp-form-stat-copy"><span class="pp-form-stat-label">Over 2.5</span>'
        f'<strong class="pp-form-stat-value">{over25}</strong></span></div>'
        '</div></section>',
        unsafe_allow_html=True,
    )
    st.markdown('<h3 class="pp-subtitle">Head-to-head</h3>', unsafe_allow_html=True)
    st.markdown(_h2h_groups_markup(context, details), unsafe_allow_html=True)


def _render_team_matches_tab(details: dict) -> None:
    home, away = details["home"], details["away"]
    side = st.session_state.get("team_side", "home")
    team = home if side == "home" else away
    st.markdown('<h2 class="pp-section-title">Team matches</h2>', unsafe_allow_html=True)
    picker = st.columns([1, 2, 2, 3])
    with picker[1]:
        st.button(
            home["name"], key="team-side-home",
            type="primary" if side == "home" else "secondary",
            on_click=lambda: setattr(st.session_state, "team_side", "home"),
        )
    with picker[2]:
        st.button(
            away["name"], key="team-side-away",
            type="primary" if side == "away" else "secondary",
            on_click=lambda: setattr(st.session_state, "team_side", "away"),
        )
    data = load_team_matches(details["competition"]["code"], details["competition"]["season"], team["name"])
    st.markdown(
        f'<h3 class="pp-subtitle">{_esc(team["name"])} · {_esc(_season_label(details["competition"]["season"]))}</h3>',
        unsafe_allow_html=True,
    )
    matches = data.get("matches") or []
    if not matches:
        st.markdown('<p class="pp-team-empty">No played matches are available for this team in this season.</p>',
                    unsafe_allow_html=True)
        return
    emblem = data["competition"].get("emblem_url")
    emblem_img = f'<img src="{_esc(emblem)}" alt="">' if emblem else ""
    cards = []
    for played in matches:
        cards.append(
            f'<article class="pp-h2h-card"><div class="pp-h2h-date">'
            f'<time datetime="{_esc(played["date"])}">{_esc(_meeting_date(played["date"]))}</time>'
            f'<span>FT</span></div>'
            f'<div class="pp-h2h-teams">'
            f'<div class="pp-h2h-side pp-h2h-home"><span class="pp-h2h-team-name">{_esc(played["home"])}</span>'
            f'{_badge(played["home"], played.get("home_crest"), "pp-badge-sm")}</div>'
            f'<div class="pp-h2h-score" aria-label="Final score {played["home_goals"]} to {played["away_goals"]}">'
            f'<span>{played["home_goals"]}</span><span>{played["away_goals"]}</span></div>'
            f'<div class="pp-h2h-side pp-h2h-away">{_badge(played["away"], played.get("away_crest"), "pp-badge-sm")}'
            f'<span class="pp-h2h-team-name">{_esc(played["away"])}</span></div>'
            f'</div></article>'
        )
    st.markdown(
        f'<div class="pp-h2h-group"><div class="pp-h2h-head">{emblem_img}<div>'
        f'<div class="pp-h2h-league">{_esc(data["competition"]["name"])} {_esc(_season_label(data["season"]))}</div>'
        f'<div class="pp-h2h-country">{_esc(data["competition"].get("country", ""))}</div></div></div>'
        f'<div class="pp-h2h-list">{"".join(cards)}</div></div>',
        unsafe_allow_html=True,
    )


def _ai_market_board(decision: dict) -> str:
    original = decision.get("original_probabilities") or {}
    ai = decision.get("ai_probabilities")
    final = decision.get("final_probabilities") or {}
    adjustment = any(
        final.get(key) is not None and original.get(key) is not None and final[key] != original[key]
        for key in ("H", "D", "A")
    )
    rows = [("Model", original, False)]
    if adjustment and ai:
        rows.append(("AI", ai, False))
    rows.append(("Final", final, True))
    pick = decision.get("pick")
    head = "".join(
        f'<span role="columnheader" class="pp-ai-outcome">{name}</span>' for name in ("Home", "Draw", "Away")
    )
    body = []
    for label, probabilities, is_final in rows:
        cells = []
        for key in ("H", "D", "A"):
            value = probabilities.get(key)
            if value is None:
                cells.append('<span role="cell" class="pp-ai-cell"></span>')
                continue
            is_pick = is_final and pick == key
            cells.append(
                f'<span role="cell" class="pp-ai-cell"><span class="pp-ai-pct">{_pct(value)}</span>'
                f'<span class="pp-ai-meter" aria-hidden="true"><span class="pp-ai-meter-fill'
                f'{" pp-ai-meter-fill-pick" if is_pick else ""}" '
                f'style="width:{max(0, min(1, value)) * 100:.2f}%"></span></span>'
                + ('<span class="pp-ai-pick-tag">Pick</span>' if is_pick else "")
                + '</span>'
            )
        body.append(
            f'<div role="row" class="pp-ai-board-row{" pp-ai-board-row-final" if is_final else ""}">'
            f'<span role="rowheader" class="pp-ai-board-label">{label}</span>{"".join(cells)}</div>'
        )
    return (
        '<div class="pp-ai-board" role="table" aria-label="Model, AI and final probabilities">'
        f'<div role="row" class="pp-ai-board-head"><span role="columnheader" '
        f'aria-label="Forecast version"></span>{head}</div>{"".join(body)}</div>'
    )


def _set_ai_section(section: str) -> None:
    st.session_state.ai_section = section


def _render_ai_panel(details: dict) -> None:
    analysis = details.get("ai_analysis")
    decision = details.get("decision") or {}
    if not analysis:
        st.markdown(
            '<section class="pp-section" aria-labelledby="ai-heading"><div class="pp-ai-head">'
            '<h2 class="pp-section-title" id="ai-heading">AI analysis</h2></div>'
            '<div class="pp-ai-panel"><p class="pp-ai-empty-lead">'
            'No AI analysis has been run for this match yet.</p>'
            '<p class="pp-ai-panel-body">The AI reviews the model&rsquo;s forecast against verified '
            'pre-kickoff evidence &mdash; recent form, head-to-head history, bookmaker odds, injuries '
            'and lineups where a provider has them.</p>'
            '<p class="pp-ai-note">Analysis runs on demand from the main PitchProb app and the nightly '
            'batch. This view updates once an analysis is stored for the match.</p>'
            '</div></section>',
            unsafe_allow_html=True,
        )
        return

    recommendation = analysis.get("recommendation") or "retain"
    label, sentence = VERDICTS.get(recommendation, (recommendation,
        "The review is recorded below. The decision engine kept the model's probabilities."))
    pill_class = {"review": " pp-ai-pill-review", "propose_adjustment": " pp-ai-pill-adjust"}.get(recommendation, "")
    st.markdown(
        f'<div class="pp-ai-head"><h2 class="pp-section-title">AI analysis</h2>'
        f'<span class="pp-ai-pill{pill_class}" data-tone="{_esc(recommendation)}">{_esc(label)}</span></div>'
        f'<p class="pp-ai-verdict-line">{_esc(sentence)}</p>',
        unsafe_allow_html=True,
    )

    sections = ("Verdict", "Review", "Evidence")
    active = st.session_state.ai_section if st.session_state.ai_section in sections else "Verdict"
    with st.container(key="ai-tabs"):
        st.markdown(
            '<div class="pp-ai-tabs-box" role="tablist" aria-label="AI analysis sections">'
            + "".join(
                f'<span role="tab" aria-selected="{name == active}" '
                f'class="pp-ai-tab{" pp-ai-tab-active" if name == active else ""}">{name}</span>'
                for name in sections
            )
            + "</div>",
            unsafe_allow_html=True,
        )
        for index, name in enumerate(sections):
            with st.container(key=f"pp-overlay-ai-{index}"):
                st.button(
                    name, key=f"ai-tab-{name.lower()}",
                    type="primary" if active == name else "secondary",
                    on_click=_set_ai_section, args=(name,),
                )

    if active == "Verdict":
        if decision.get("no_pick"):
            st.markdown(
                '<div class="pp-ai-panel"><h3 class="pp-ai-panel-title">No forecast published</h3>'
                '<p class="pp-ai-panel-body">The evidence available before kickoff did not meet the '
                'decision engine&rsquo;s requirements, so this match is not put forward as a prediction.'
                '</p></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="pp-ai-panel"><h3 class="pp-ai-panel-title">Forecast</h3>'
                f'{_ai_market_board(decision)}</div>',
                unsafe_allow_html=True,
            )
    elif active == "Review":
        blocks = ['<div class="pp-ai-panel"><h3 class="pp-ai-panel-title">What the review found</h3>',
                  f'<p class="pp-ai-summary">{_esc(analysis.get("evidence_summary") or "No summary was returned.")}</p>']
        factor_blocks = []
        for heading, factors, tone in (
            ("Supports the model", analysis.get("supporting_factors") or [], "for"),
            ("Challenges the model", analysis.get("challenging_factors") or [], "against"),
        ):
            if not factors:
                continue
            items = "".join(
                f'<li class="pp-ai-factor-item"><span class="pp-ai-factor-mark" aria-hidden="true">'
                f'{"+" if tone == "for" else "–"}</span><span>{_esc(factor)}</span></li>'
                for factor in factors
            )
            factor_blocks.append(
                f'<div class="pp-ai-factor-block"><h4 class="pp-ai-factor-head">{heading}</h4>'
                f'<ul class="pp-ai-factor-list">{items}</ul></div>'
            )
        if factor_blocks:
            blocks.append(f'<div class="pp-ai-factor-cols">{"".join(factor_blocks)}</div>')
        if analysis.get("draw_observations"):
            blocks.append(
                f'<p class="pp-ai-draw"><span class="pp-ai-draw-label">Draw</span>'
                f'<span>{_esc(analysis["draw_observations"])}</span></p>'
            )
        blocks.append('</div>')
        st.markdown("".join(blocks), unsafe_allow_html=True)
    else:
        rows = _evidence_rows(analysis.get("missing_or_uncertain") or [])
        if rows:
            body = "".join(
                f'<div class="pp-ai-evidence-row"><span class="pp-ai-evidence-label">{_esc(label)}</span>'
                f'<span class="pp-ai-evidence-reason">{_esc(reason if reason is not None else "Not verified at the forecast cutoff.")}</span></div>'
                for label, reason in rows
            )
            st.markdown(
                '<div class="pp-ai-panel"><h3 class="pp-ai-panel-title">Data quality</h3>'
                '<p class="pp-ai-panel-body">These modules were missing or unverified when the analysis ran.</p>'
                f'<div class="pp-ai-evidence-list">{body}</div></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="pp-ai-panel"><h3 class="pp-ai-panel-title">Data quality</h3>'
                '<p class="pp-ai-quality-ok">All key evidence was available at the forecast cutoff.</p></div>',
                unsafe_allow_html=True,
            )

    forecast = details.get("forecast") or {}
    analyzed = _parse_kickoff(analysis["created_at"].replace("Z", "+00:00")) if analysis.get("created_at") else None
    meta = "Analyzed " + (f"{analyzed.day} {analyzed:%b}, {analyzed:%H:%M} UTC" if analyzed else "—")
    if analysis.get("analysis_confidence"):
        meta += f", {analysis['analysis_confidence']} confidence"
    if forecast.get("model"):
        meta += f", model {forecast['model']}"
    st.markdown(
        f'<p class="pp-ai-meta">{_esc(meta)}</p>'
        '<p class="pp-ai-disclaimer">The AI review is advisory context, not verified fact. It cannot '
        'set probabilities directly &mdash; every change passes through the decision engine, and the '
        'published forecast stays a statistical estimate.</p>',
        unsafe_allow_html=True,
    )


def _render_match_detail(match_id: int) -> None:
    with st.container(border=True, key="match-details-pane"):
        details = load_match_details(match_id)
        competition = details["competition"]
        home, away = details["home"], details["away"]
        stage_label = f" · {competition['stage']}" if competition.get("stage") else ""
        neutral = '<span class="pp-flag-chip">Neutral venue</span>' if details.get("neutral") else ""
        st.markdown(
            f'<div class="pp-detail-sticky"><div>'
            f'<p class="pp-detail-league">{_esc(competition["name"])}{_esc(stage_label)}</p>'
            f'<p class="pp-detail-kickoff">{_esc(_kick_short(details["kickoff_utc"]))} UTC</p></div>{neutral}</div>',
            unsafe_allow_html=True,
        )
        result = details.get("result")
        forecast = details.get("forecast")
        hero = [
            '<div class="pp-detail-hero"><div class="pp-detail-teams">',
            f'<div class="pp-detail-team">{_badge(home["name"], home.get("badge_url"), "pp-badge-lg")}'
            f'<span class="pp-detail-team-name">{_esc(home["name"])}</span></div>',
            (f'<div class="pp-detail-score">{result["home_goals"]}–{result["away_goals"]}</div>'
             if result else '<div class="pp-detail-vs">vs</div>'),
            f'<div class="pp-detail-team">{_badge(away["name"], away.get("badge_url"), "pp-badge-lg")}'
            f'<span class="pp-detail-team-name">{_esc(away["name"])}</span></div>',
            '</div>',
        ]
        if forecast:
            entries = {
                "H": home["name"],
                "D": "the draw",
                "A": away["name"],
            }
            ranked = sorted(
                (("H", forecast["p_home"]), ("D", forecast["p_draw"]), ("A", forecast["p_away"])),
                key=lambda item: item[1], reverse=True,
            )
            runner_up = next(item for item in ranked if item[0] != forecast["pick"])
            lead = forecast.get("lead_points") or 0
            runner_up_text = (
                f' against {round(runner_up[1] * 100)}% for {_esc(entries[runner_up[0]])} (a {lead}-point lead)'
                if lead > 0 else ""
            )
            hero.append(
                f'<p class="pp-plain-explain">The model leans {_esc(entries[forecast["pick"]])}, '
                f'{round(forecast["pick_prob"] * 100)}%{runner_up_text}.</p>'
            )
        else:
            hero.append(
                f'<p class="pp-muted">{_esc(details.get("note") or "No forecast available for this match.")}</p>'
            )
        hero.append('</div>')
        st.markdown("".join(hero), unsafe_allow_html=True)
        if result and forecast:
            pick_name = home["name"] if forecast["pick"] == "H" else away["name"] if forecast["pick"] == "A" else "Draw"
            outcome_name = OUTCOME_NAMES.get(result["outcome"], result["outcome"])
            hit = forecast["pick"] == result["outcome"]
            st.markdown(
                f'<div class="pp-forecast-result">'
                f'<div><span class="pp-stat-label">Forecast</span>'
                f'<strong class="pp-forecast-value">{_esc(pick_name)} · {round(forecast["pick_prob"] * 100)}%</strong></div>'
                f'<div><span class="pp-stat-label">Result</span>'
                f'<strong class="pp-forecast-value">{result["home_goals"]}–{result["away_goals"]} · {_esc(outcome_name)}</strong></div>'
                f'<span class="pp-result-badge {"hit" if hit else "miss"}">{"✓" if hit else "✕"} '
                f'{"Pick right" if hit else "Pick missed"}</span></div>',
                unsafe_allow_html=True,
            )
        flags = details.get("flags") or []
        if flags:
            chips = "".join(f'<span class="pp-flag-chip">{_esc(_flag_text(flag))}</span>' for flag in flags)
            st.markdown(f'<div class="pp-flag-row">{chips}</div>', unsafe_allow_html=True)

        tabs = st.tabs(list(DETAIL_TABS))
        with tabs[0]:
            _render_overview_tab(details)
        with tabs[1]:
            _render_goals_tab(details)
        with tabs[2]:
            _render_score_tab(details)
        with tabs[3]:
            _render_corners_tab(details)
        with tabs[4]:
            _render_form_tab(details)
        with tabs[5]:
            _render_team_matches_tab(details)
        with tabs[6]:
            _render_ai_panel(details)


def _open_match_from_weekly(match_id: int, kickoff_utc: str) -> None:
    st.session_state.page = "Matches"
    st.session_state.match_date = _parse_kickoff(kickoff_utc).date()
    st.session_state.selected_match_id = match_id
    st.session_state.ai_section = "Verdict"
    st.session_state.team_side = "home"


def _toggle_weekly_row(match_id: int) -> None:
    current = st.session_state.get("weekly_expanded_id")
    st.session_state.weekly_expanded_id = None if current == match_id else match_id


def _weekly_match_markup(pick: dict, expanded: bool) -> str:
    h2h = pick.get("h2h") or {"meetings": 0, "home_wins": 0, "draws": 0, "away_wins": 0}
    if h2h["meetings"]:
        h2h_stats = (
            '<div class="pp-weekly-h2h-stats">'
            f'<div><span>{_esc(pick["home"])}</span><strong>{h2h["home_wins"]} wins</strong></div>'
            f'<div><span>Draws</span><strong>{h2h["draws"]}</strong></div>'
            f'<div><span>{_esc(pick["away"])}</span><strong>{h2h["away_wins"]} wins</strong></div>'
            '</div>'
        )
        h2h_label = f'Last {h2h["meetings"]} meetings'
    else:
        h2h_stats = '<p class="pp-muted">No previous meetings on record.</p>'
        h2h_label = "No previous meetings"
    forecast = {
        "p_home": pick["probs"]["H"], "p_draw": pick["probs"]["D"], "p_away": pick["probs"]["A"],
        "pick": pick["event"],
    }
    details = ""
    if expanded:
        details = (
            f'<div class="pp-weekly-row-details">'
            f'<div><div class="pp-weekly-h2h-heading"><strong>Head-to-head</strong>'
            f'<span>{_esc(h2h_label)}</span></div>{h2h_stats}</div>'
            f'<div class="pp-weekly-forecast"><p class="pp-weekly-forecast-copy">Selected prediction: '
            f'<strong>{_esc(pick["label"])} · {_pct(pick["p"])}</strong></p>{_prob_bar(forecast)}</div>'
            '</div>'
        )
    return (
        f'<div class="{"pp-weekly-row-open" if expanded else "pp-weekly-row-closed"}">'
        '<div class="pp-weekly-row-summary">'
        f'<time class="pp-weekly-date-cell" datetime="{_esc(pick["kickoff_utc"])}">'
        f'{_esc(_kick_padded(pick["kickoff_utc"]))}</time>'
        '<span class="pp-weekly-match-teams">'
        f'<span class="pp-weekly-team">{_badge(pick["home"], pick.get("home_crest"))}<strong>{_esc(pick["home"])}</strong></span>'
        '<span class="pp-weekly-vs">vs</span>'
        f'<span class="pp-weekly-team">{_badge(pick["away"], pick.get("away_crest"))}<strong>{_esc(pick["away"])}</strong></span>'
        '</span>'
        f'<span class="pp-weekly-prediction">{_esc(pick["label"])}</span>'
        f'<strong class="pp-weekly-probability">{_pct(pick["p"])}</strong>'
        '<svg class="pp-weekly-chevron" viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="m6 9 6 6 6-6" fill="none" stroke="currentColor" stroke-width="2"/></svg>'
        f'</div>{details}</div>'
    )


def _render_weekly() -> None:
    with connect() as conn:
        weekly = weekly_slate_data(conn)
    picks = weekly["result_slate"]
    scores = weekly["correct_score_slate"]
    week_start = date.fromisoformat(weekly["week_start"])
    week_end = date.fromisoformat(weekly["week_end"])
    week_label = f"{week_start.day} {week_start:%b} – {week_end.day} {week_end:%b} {week_end.year}"
    expected = f"{picks['expected_correct']:.1f} of {picks['n']}" if picks["n"] else "—"
    all_chance = f"{picks['chance_all_correct']:.2%}" if picks["n"] else "—"

    st.markdown(
        '<header class="pp-weekly-header"><div class="pp-weekly-copy">'
        '<h1 class="pp-weekly-title">Selected match forecasts</h1>'
        '<p class="pp-weekly-intro">Highest-probability 1X2 selections from the Premier League, '
        'La Liga, Serie A and Bundesliga.</p>'
        f'<p class="pp-weekly-date">{_esc(week_label)} · Times in UTC</p></div>'
        '<div class="pp-weekly-metrics">'
        '<div class="pp-weekly-metric"><span class="pp-weekly-metric-icon">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/>'
        '<path d="m8 12 2.5 2.5L16 9"/></svg></span>'
        f'<span class="pp-weekly-metric-label">Expected correct results</span>'
        f'<strong class="pp-weekly-metric-value">{_esc(expected)}</strong></div>'
        '<div class="pp-weekly-metric"><span class="pp-weekly-metric-icon">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 19V5m0 14h16"/>'
        '<path d="M8 15v-4m4 4V7m4 8V3"/></svg></span>'
        f'<span class="pp-weekly-metric-label">Chance all selected results are correct</span>'
        f'<strong class="pp-weekly-metric-value">{_esc(all_chance)}</strong></div>'
        '</div></header>',
        unsafe_allow_html=True,
    )

    if picks["picks"]:
        league_counts: dict[str, int] = {}
        league_names: dict[str, str] = {}
        league_emblems: dict[str, str | None] = {}
        for pick in picks["picks"]:
            league_counts[pick["league"]] = league_counts.get(pick["league"], 0) + 1
            league_names[pick["league"]] = pick["league_name"]
            league_emblems[pick["league"]] = pick["league_emblem_url"]
        league_codes = [code for code in ("PL", "PD", "SA", "BL1") if code in league_counts]
        options = ["all", *league_codes]
        if st.session_state.weekly_league_filter not in options:
            st.session_state.weekly_league_filter = "all"
        st.markdown(
            f'<div class="pp-weekly-count">{picks["n"]} of 13 matches</div>',
            unsafe_allow_html=True,
        )
        with st.container(key="weekly-filter-row"):
            filter_columns = st.columns(len(options))
            for code, column in zip(options, filter_columns):
                label = "All" if code == "all" else league_names[code]
                count = len(picks["picks"]) if code == "all" else league_counts[code]
                with column:
                    with st.container(key=f"weekly-filter-chip-{code}"):
                        st.button(
                            f"{label} ({count})",
                            key=f"weekly-filter-button-{code}",
                            type="primary" if st.session_state.weekly_league_filter == code else "secondary",
                            use_container_width=True,
                            on_click=_set_weekly_league_filter,
                            args=(code,),
                        )
        visible_picks = [
            pick for pick in picks["picks"]
            if st.session_state.weekly_league_filter == "all"
            or pick["league"] == st.session_state.weekly_league_filter
        ]
        grouped: dict[str, list[dict]] = {}
        for pick in visible_picks:
            grouped.setdefault(pick["league"], []).append(pick)
        sorted_groups = sorted(
            grouped.items(),
            key=lambda group: (-max(pick["p"] for pick in group[1]), league_names[group[0]]),
        )
        st.markdown(
            '<div class="pp-weekly-table-head"><span>Date &amp; time (UTC)</span>'
            '<span>Match</span><span>Prediction</span><span>Probability</span><span></span></div>',
            unsafe_allow_html=True,
        )
        for code, group_picks in sorted_groups:
            emblem = league_emblems[code]
            emblem_markup = f'<img src="{_esc(emblem)}" alt="">' if emblem else ""
            with st.container(border=True, key=f"weekly-league-{code}"):
                st.markdown(
                    f'<div class="pp-weekly-league-head">{emblem_markup}'
                    f'<strong class="pp-weekly-league-name">{_esc(league_names[code])}</strong>'
                    f'<span class="pp-weekly-league-count">({len(group_picks)})</span>'
                    '<svg class="pp-weekly-chevron" viewBox="0 0 24 24" aria-hidden="true">'
                    '<path d="m6 9 6 6 6-6" fill="none" stroke="currentColor" stroke-width="2"/></svg></div>',
                    unsafe_allow_html=True,
                )
                for pick in group_picks:
                    expanded = st.session_state.get("weekly_expanded_id") == pick["id"]
                    with st.container(key=f"weekly-row-{pick['id']}"):
                        with st.container(key=f"pp-overlay-weekly-{pick['id']}"):
                            st.button(
                                f"Toggle details for {pick['home']} versus {pick['away']}",
                                key=f"weekly-toggle-{pick['id']}",
                                type="primary" if expanded else "secondary",
                                on_click=_toggle_weekly_row,
                                args=(pick["id"],),
                            )
                        st.markdown(_weekly_match_markup(pick, expanded), unsafe_allow_html=True)
                    if expanded:
                        with st.container(key=f"weekly-link-{pick['id']}"):
                            st.button(
                                "Open match details",
                                key=f"weekly-open-{pick['id']}",
                                on_click=_open_match_from_weekly,
                                args=(pick["id"], pick["kickoff_utc"]),
                            )
    else:
        st.info("No upcoming result forecasts are available this week.")

    st.markdown(
        '<section class="pp-weekly-section" aria-labelledby="weekly-scores-title">'
        '<div class="pp-weekly-score-head"><div class="pp-weekly-score-title">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/>'
        '<circle cx="12" cy="12" r="4"/><path d="m12 3v3m0 12v3m-9-9h3m12 0h3"/></svg>'
        '<h2 id="weekly-scores-title">Correct-score forecasts</h2></div>'
        '<span>Up to 4 matches</span></div>'
        '<p class="pp-weekly-note">Exact scores are low-probability outcomes. These are the most '
        'likely scorelines in the available fixtures.</p></section>',
        unsafe_allow_html=True,
    )
    if not scores["picks"]:
        st.info("Correct-score forecasts are not available for this week.")
    else:
        card_columns = st.columns(2)
        for index, pick in enumerate(scores["picks"]):
            with card_columns[index % 2], st.container(key=f"weekly-score-{pick['id']}"):
                with st.container(key=f"pp-overlay-score-{pick['id']}"):
                    st.button(
                        f"Match details: {pick['home']} versus {pick['away']}",
                        key=f"weekly-score-open-{pick['id']}",
                        on_click=_open_match_from_weekly,
                        args=(pick["id"], pick["kickoff_utc"]),
                    )
                kickoff = _parse_kickoff(pick["kickoff_utc"])
                alternatives = " · ".join(
                    f"{score} ({_pct(probability, 1)})" for score, probability in pick.get("alternatives", [])
                )
                st.markdown(
                    f'<article class="pp-weekly-score-card">'
                    f'<div class="pp-weekly-score-meta">'
                    f'<span class="pp-weekly-score-league">'
                    + (f'<img src="{_esc(pick["league_emblem_url"])}" alt="">' if pick.get("league_emblem_url") else "")
                    + f'{_esc(pick["league_name"])}</span>'
                    f'<time datetime="{_esc(pick["kickoff_utc"])}">{_esc(_kick_short(pick["kickoff_utc"]))}</time>'
                    f'<span class="pp-weekly-score-prob"><small>Probability</small>'
                    f'<strong>{_pct(pick["p"], 1)}</strong></span></div>'
                    f'<div class="pp-weekly-score-match">'
                    f'<span class="pp-weekly-score-team">{_badge(pick["home"], pick.get("home_crest"))}'
                    f'<strong>{_esc(pick["home"])}</strong></span>'
                    f'<strong class="pp-weekly-score-box">{_esc(pick["score"])}</strong>'
                    f'<span class="pp-weekly-score-team">{_badge(pick["away"], pick.get("away_crest"))}'
                    f'<strong>{_esc(pick["away"])}</strong></span>'
                    f'</div>'
                    + (f'<p class="pp-weekly-alts">Alternatives: {_esc(alternatives)}</p>' if alternatives else "")
                    + '</article>',
                    unsafe_allow_html=True,
                )


def _set_weekly_league_filter(league: str) -> None:
    st.session_state.weekly_league_filter = league


def _results_trend_svg(points: list[dict]) -> str:
    if not points:
        return '<p class="pp-muted">No graded matches in this period.</p>'
    left, right, top, bottom = 48, 684, 24, 220
    plot_height = bottom - top
    coords = []
    total = hits = 0
    for index, point in enumerate(points):
        total += point["n"]
        hits += point["hits"]
        x = (left + right) / 2 if len(points) == 1 else left + index / (len(points) - 1) * (right - left)
        accuracy = hits / total if total else 0
        coords.append((x, bottom - accuracy * plot_height, point["date"], accuracy))
    line = " ".join(
        f'{"M" if index == 0 else "L"}{x:.1f},{y:.1f}'
        for index, (x, y, _, _) in enumerate(coords)
    )
    area = f"{line} L{coords[-1][0]:.1f},{bottom} L{coords[0][0]:.1f},{bottom} Z"
    y_ticks = []
    for value in (0, 0.25, 0.5, 0.75, 1):
        y = bottom - value * plot_height
        y_ticks.append(
            f'<g><line class="pp-results-grid" x1="{left}" x2="{right}" y1="{y:.1f}" y2="{y:.1f}"/>'
            f'<text class="pp-results-axis-label" x="{left - 8}" y="{y + 4:.1f}" text-anchor="end">{value:.0%}</text></g>'
        )
    indexes = sorted(set((0, round((len(coords) - 1) / 3), round((len(coords) - 1) * 2 / 3), len(coords) - 1)))
    x_ticks = []
    for index in indexes:
        x, _, day, _ = coords[index]
        day_date = date.fromisoformat(day)
        label = f"{day_date:%b} {day_date.day}"
        x_ticks.append(
            f'<text class="pp-results-axis-label" x="{x:.1f}" y="{bottom + 25}" text-anchor="middle">{_esc(label)}</text>'
        )
    markers = "".join(
        f'<circle class="pp-results-point" cx="{x:.1f}" cy="{y:.1f}" r="4"/>' for x, y, _, _ in coords
    )
    target_y = bottom - 0.6 * plot_height
    latest = coords[-1]
    return (
        '<svg class="pp-results-svg" viewBox="0 0 700 270" role="img" aria-label="Cumulative pick accuracy over time">'
        '<defs><linearGradient id="pp-results-fill" x1="0" x2="0" y1="0" y2="1">'
        '<stop offset="0%" stop-color="var(--hit)" stop-opacity=".22"/>'
        '<stop offset="100%" stop-color="var(--hit)" stop-opacity="0"/></linearGradient></defs>'
        f'{"".join(y_ticks)}'
        f'<line class="pp-results-target-line" x1="{left}" x2="{right}" y1="{target_y:.1f}" y2="{target_y:.1f}"/>'
        f'<path d="{area}" fill="url(#pp-results-fill)"/><path class="pp-results-line" d="{line}"/>'
        f'{markers}{"".join(x_ticks)}'
        f'<text class="pp-results-latest" x="{latest[0]:.1f}" y="{max(top + 10, latest[1] - 12):.1f}" text-anchor="end">{latest[3]:.1%}</text>'
        '</svg>'
    )


def _confidence_svg(bands: list[dict]) -> str:
    if not bands:
        return '<p class="pp-muted">There are not enough forecasts to draw this chart.</p>'
    width, height, chart_top, chart_bottom = 400, 190, 18, 148
    plot_height = chart_bottom - chart_top
    bar_width = min(42, 260 / len(bands))
    grid = "".join(
        f'<line class="pp-chart-line" x1="42" x2="390" y1="{chart_bottom - value * plot_height:.1f}" '
        f'y2="{chart_bottom - value * plot_height:.1f}"/>'
        f'<text class="pp-chart-text" x="5" y="{chart_bottom - value * plot_height + 3:.1f}">{round(value * 100)}%</text>'
        for value in (0, 0.5, 1)
    )
    bars = []
    for index, band in enumerate(bands):
        center = 62 + index * 64
        bar_height = band["hit_rate"] * plot_height
        confidence_y = chart_bottom - band["confidence"] * plot_height
        bars.append(
            f'<rect class="pp-chart-accent" x="{center - bar_width / 2:.1f}" '
            f'y="{chart_bottom - bar_height:.1f}" width="{bar_width:.1f}" height="{bar_height:.1f}" rx="4"/>'
            f'<circle cx="{center}" cy="{confidence_y:.1f}" r="4" fill="var(--surface)" stroke="var(--ink)" stroke-width="2"/>'
            f'<text class="pp-chart-text" x="{center}" y="166" text-anchor="middle">'
            f'{round(band["from"] * 100)}–{round(band["to"] * 100)}%</text>'
        )
    return (
        f'<svg class="pp-chart" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="Top-pick accuracy by forecast confidence band">{grid}{"".join(bars)}</svg>'
    )


def _calibration_svg(points: list[dict]) -> str:
    if not points:
        return '<p class="pp-muted">There are not enough forecasts to draw this chart.</p>'
    left, top, size = 42, 14, 230
    grid = ""
    for value in (0, 0.5, 1):
        x = left + value * size
        y = top + size - value * size
        grid += (
            f'<line class="pp-chart-line" x1="{x}" x2="{x}" y1="{top}" y2="{top + size}"/>'
            f'<line class="pp-chart-line" x1="{left}" x2="{left + size}" y1="{y}" y2="{y}"/>'
            f'<text class="pp-chart-text" x="{x}" y="{top + size + 17}" text-anchor="middle">{round(value * 100)}%</text>'
            f'<text class="pp-chart-text" x="5" y="{y + 3}">{round(value * 100)}%</text>'
        )
    dots = "".join(
        f'<circle class="pp-chart-point" cx="{left + point["confidence"] * size:.1f}" '
        f'cy="{top + size - point["hit_rate"] * size:.1f}" '
        f'r="{max(4, min(9, 3 + point["n"] / 20)):.1f}"/>'
        for point in points
    )
    return (
        '<svg class="pp-chart" viewBox="0 0 310 280" role="img" '
        'aria-label="Forecast confidence compared with actual pick accuracy">'
        f'{grid}<line x1="{left}" y1="{top + size}" x2="{left + size}" y2="{top}" '
        f'stroke="var(--muted)" stroke-dasharray="4 4"/>{dots}'
        f'<text class="pp-chart-text" x="{left + size / 2}" y="276" text-anchor="middle">'
        'Average forecast confidence</text>'
        f'<text class="pp-chart-text" transform="translate(14 {top + size / 2}) rotate(-90)" '
        'text-anchor="middle">Observed top-pick accuracy</text></svg>'
    )


def _render_results() -> None:
    days = load_result_days()
    if not days:
        st.info("No graded matches are available yet.")
        return
    title_col, period_col = st.columns([1.7, 0.55], vertical_alignment="center")
    title_col.markdown(
        '<div class="pp-results-title"><svg viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M4 20V12h4v8H4Zm6 0V5h4v15h-4Zm6 0V9h4v11h-4Z"/></svg>'
        '<div><h1>Results</h1><p>Match results and prediction performance.</p></div></div>',
        unsafe_allow_html=True,
    )
    period = period_col.selectbox(
        "Results window", (7, 30, 90), index=1,
        format_func=lambda value: f"Last {value} Days", label_visibility="collapsed", key="results-period",
    )
    today = datetime.now(timezone.utc).date()
    first_day = today - timedelta(days=period - 1)
    previous_first_day = first_day - timedelta(days=period)
    current_days = sorted(
        (item for item in days if first_day.isoformat() <= item["date"] <= today.isoformat()),
        key=lambda item: item["date"],
    )
    previous_days = [item for item in days if previous_first_day.isoformat() <= item["date"] < first_day.isoformat()]
    current_n = sum(item["n"] for item in current_days)
    current_hits = sum(item["hits"] for item in current_days)
    previous_n = sum(item["n"] for item in previous_days)
    previous_hits = sum(item["hits"] for item in previous_days)
    accuracy = current_hits / current_n if current_n else 0
    accuracy_change = (accuracy - previous_hits / previous_n) * 100 if previous_n else None
    change_class = "pp-results-positive" if accuracy_change is None or accuracy_change >= 0 else "pp-results-negative"
    change_text = (
        "No previous sample" if accuracy_change is None
        else f'{"↑ +" if accuracy_change >= 0 else "↓ "}{abs(accuracy_change):.1f}% vs previous'
    )
    accuracy_text = f"{accuracy:.1%}" if current_n else "—"
    st.markdown(
        '<section class="pp-results-kpis" aria-label="Results summary">'
        f'<article class="pp-results-kpi"><svg class="pp-results-trophy" viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M7 3h10v3h4v3a5 5 0 0 1-5 5h-.3A5 5 0 0 1 13 16v2h4v3H7v-3h4v-2a5 5 0 0 1-2.7-2H8a5 5 0 0 1-5-5V6h4V3Zm0 5H5v1a3 3 0 0 0 2.2 2.9A8 8 0 0 1 7 9V8Zm10 0v1a8 8 0 0 1-.2 2.9A3 3 0 0 0 19 9V8h-2Z"/></svg>'
        f'<div><strong>{accuracy_text}</strong><span>Accuracy</span><small class="{change_class}">{_esc(change_text)}</small></div></article>'
        '<article class="pp-results-kpi"><svg class="pp-results-hit" viewBox="0 0 24 24" aria-hidden="true">'
        '<circle cx="12" cy="12" r="10"/><path d="m7 12 3.2 3.2L17.5 8"/></svg>'
        f'<div><strong>{current_hits}</strong><span>Correct Picks</span></div></article>'
        '<article class="pp-results-kpi"><svg class="pp-results-miss" viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="m6 6 12 12M18 6 6 18"/></svg>'
        f'<div><strong>{current_n - current_hits}</strong><span>Wrong Picks</span></div></article>'
        '<article class="pp-results-kpi"><svg class="pp-results-trend-icon" viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M3 19V5m0 14h18M6 15l4-5 4 3 5-7m-4 0h4v4"/></svg>'
        f'<div><strong>{current_n}</strong><span>Total Matches</span></div></article></section>',
        unsafe_allow_html=True,
    )
    trend_col, breakdown_col = st.columns([1.85, 1], gap="medium")
    with trend_col:
        trend_points = [{"date": item["date"], "n": item["n"], "hits": item["hits"]} for item in current_days]
        st.markdown(
            '<section class="pp-results-panel"><div class="pp-results-chart-heading"><h2>Performance Trend</h2>'
            '<div class="pp-results-legend"><span><i class="pp-results-dot"></i>Accuracy</span>'
            '<span><i class="pp-results-target"></i>Target (60%)</span></div></div>'
            f'{_results_trend_svg(trend_points)}</section>',
            unsafe_allow_html=True,
        )
    with breakdown_col:
        if current_n:
            incorrect = current_n - current_hits
            breakdown = (
                f'<div class="pp-results-donut" style="background:conic-gradient(var(--hit) {accuracy:.4%}, var(--miss) 0)" '
                f'role="img" aria-label="{current_hits} correct picks and {incorrect} incorrect picks">'
                f'<span class="pp-results-donut-inner"><strong>{accuracy:.1%}</strong><small>Accuracy</small></span></div>'
                '<div class="pp-results-breakdown-legend">'
                f'<div><i class="pp-results-dot"></i><span>Correct<strong>{accuracy:.1%}</strong></span></div>'
                f'<div><i class="pp-results-dot pp-results-miss-dot"></i><span>Incorrect<strong>{1 - accuracy:.1%}</strong></span></div>'
                '</div>'
            )
            breakdown_content = f'<div class="pp-results-breakdown">{breakdown}</div>'
        else:
            breakdown_content = '<p class="pp-muted">No graded matches in this period.</p>'
        st.markdown(
            f'<section class="pp-results-panel"><h2>Prediction Breakdown</h2>{breakdown_content}</section>',
            unsafe_allow_html=True,
        )
    day_options = [item["date"] for item in days]
    default_day = st.session_state.results_date if st.session_state.results_date in day_options else day_options[0]
    st.session_state.results_date = default_day
    selected_date = date.fromisoformat(default_day)
    st.markdown(
        '<div class="pp-results-match-section"><div class="pp-results-match-head"><h2>Match results</h2>'
        f'<span>{selected_date:%b} {selected_date.day}</span></div></div>',
        unsafe_allow_html=True,
    )
    with st.container(key="day-chips"):
        chip_columns = st.columns(len(day_options))
        for column, day_value in zip(chip_columns, day_options):
            day_date = date.fromisoformat(day_value)
            count = next(item["n"] for item in days if item["date"] == day_value)
            with column:
                st.button(
                    f"{day_date:%b} {day_date.day} · {count}",
                    key=f"day-chip-{day_value}",
                    type="primary" if day_value == default_day else "secondary",
                    on_click=lambda picked=day_value: setattr(st.session_state, "results_date", picked),
                )
    result_day = default_day
    selected_date = date.fromisoformat(result_day)
    results = load_results(result_day)
    if results["summary"]["n"] == 0:
        st.info("No graded matches for this day. Choose another day to review results.")
        return
    for league in results["leagues"]:
        emblem = f'<img src="{_esc(league["emblem_url"])}" alt="">' if league.get("emblem_url") else ""
        rows = []
        for match in league["matches"]:
            result = match.get("result") or {}
            forecast = match.get("forecast")
            pick_text = ""
            if forecast:
                pick_name = (match["home"] if forecast["pick"] == "H"
                             else match["away"] if forecast["pick"] == "A" else "Draw")
                pick_text = f'<span>Pick: {_esc(pick_name)}</span>'
            hit_badge = ""
            if match.get("pick_hit") is not None:
                hit_badge = (
                    f'<span class="pp-result-badge {"hit" if match["pick_hit"] else "miss"}">'
                    f'{"✓" if match["pick_hit"] else "✕"} '
                    f'{"Pick right" if match["pick_hit"] else "Pick missed"}</span>'
                )
            rows.append(
                f'<div class="pp-result-row">'
                f'<div class="pp-result-teams">'
                f'<span class="pp-team-line">{_badge(match["home"], match.get("home_crest"))}<span class="pp-team-name">{_esc(match["home"])}</span></span>'
                f'<span class="pp-team-line">{_badge(match["away"], match.get("away_crest"))}<span class="pp-team-name">{_esc(match["away"])}</span></span>'
                f'</div>'
                f'<div class="pp-result-forecast">{_prob_bar(forecast, outcome=result.get("outcome"))}{pick_text}</div>'
                f'<strong class="pp-result-score">{result.get("home_goals", "—")}–{result.get("away_goals", "—")}</strong>'
                f'<div class="pp-result-badge-cell">{hit_badge}</div></div>'
            )
        st.markdown(
            f'<section class="pp-result-league"><h3 class="pp-result-league-head">{emblem}'
            f'<span class="pp-league-name">{_esc(league["name"])}</span>'
            f'<span class="pp-league-count">{len(league["matches"])}</span></h3>'
            f'<div>{"".join(rows)}</div></section>',
            unsafe_allow_html=True,
        )


def _render_insights() -> None:
    st.title("Insights")
    with st.container(key="source-tabs"):
        source_tabs = st.columns([1, 1])
        with source_tabs[0]:
            st.button(
                "Old matches", key="insights-backtest",
                type="primary" if st.session_state.insights_source == "backtest" else "secondary",
                use_container_width=True,
                on_click=lambda: setattr(st.session_state, "insights_source", "backtest"),
            )
        with source_tabs[1]:
            st.button(
                "Live forecasts", key="insights-live",
                type="primary" if st.session_state.insights_source == "live" else "secondary",
                use_container_width=True,
                on_click=lambda: setattr(st.session_state, "insights_source", "live"),
            )
    data = load_insights(st.session_state.insights_source)
    if not data["available"]:
        st.info(data.get("note") or "Backtest results are not available.")
        return
    if data["n"] == 0:
        st.info("No graded live forecasts yet. Insights appear after forecast results are recorded.")
        return
    st.markdown(
        f'<p class="pp-insight-intro">{data["n"]} graded live '
        f'{"forecast" if data["n"] == 1 else "forecasts"}. These summaries describe recorded '
        'predictions, not future outcomes.</p>',
        unsafe_allow_html=True,
    )
    if data["n"] < 100:
        st.markdown(
            '<p class="pp-small-sample">Early sample: fewer than 100 graded matches. '
            'Treat these patterns as provisional.</p>',
            unsafe_allow_html=True,
        )

    left, right = st.columns(2, gap="medium")
    with left:
        with st.container(border=True, key="panel-confidence"):
            st.markdown(
                '<h2 class="pp-panel-title">When the model says 60%, how often is it right?</h2>'
                '<p class="pp-panel-caption">Pick accuracy by top-outcome confidence. '
                'Dots show average forecast confidence.</p>',
                unsafe_allow_html=True,
            )
            st.markdown(_confidence_svg(data["confidence"]), unsafe_allow_html=True)
    with right:
        with st.container(border=True, key="panel-threshold"):
            st.markdown(
                '<h2 class="pp-panel-title">Does a bigger lead mean a safer pick?</h2>'
                '<p class="pp-panel-caption">A lead is the top probability minus the next-highest '
                'probability.</p>',
                unsafe_allow_html=True,
            )
            minimum = st.slider("Minimum lead", 0, 30, step=5, key="insight-min-lead")
            visible = [band for band in data["thresholds"] if band["from"] >= minimum / 100]
            n = sum(band["n"] for band in visible)
            hits = sum(band["n"] * band["hit_rate"] for band in visible)
            rate = hits / n if n else None
            summary = (
                f"{n} {'match' if n == 1 else 'matches'} remain"
                + (f" · {round(rate * 100)}% of top picks were right" if rate is not None else "")
            )
            st.markdown(f'<p class="pp-threshold-summary">{_esc(summary)}</p>', unsafe_allow_html=True)
            rows = "".join(
                f'<tr><td>{round(band["from"] * 100)}–{round(band["to"] * 100)} points</td>'
                f'<td>{band["n"]}</td><td>{round(band["hit_rate"] * 100)}%</td></tr>'
                for band in data["thresholds"]
            )
            st.markdown(
                '<table class="pp-data-table"><thead><tr><th>Lead</th><th>Matches</th>'
                f'<th>Pick accuracy</th></tr></thead><tbody>{rows}</tbody></table>',
                unsafe_allow_html=True,
            )
    left, right = st.columns(2, gap="medium")
    with left:
        with st.container(border=True, key="panel-calibration"):
            st.markdown(
                '<h2 class="pp-panel-title">Are the percentages honest?</h2>'
                '<p class="pp-panel-caption">Points closer to the dotted line are better calibrated.</p>',
                unsafe_allow_html=True,
            )
            st.markdown(_calibration_svg(data["calibration"]), unsafe_allow_html=True)
    with right:
        with st.container(border=True, key="panel-comparison"):
            st.markdown(
                '<h2 class="pp-panel-title">How does the model compare?</h2>'
                '<p class="pp-panel-caption">Lower log loss is better. Only forecasts stored for the '
                'same graded matches are compared.</p>',
                unsafe_allow_html=True,
            )
            if data["comparison"]:
                rows = "".join(
                    f'<tr><td>{_esc(item["model"])}</td><td>{item["n"]}</td>'
                    f'<td>{item["logloss"]:.3f}</td>'
                    f'<td>{"—" if item["pick_rate"] is None else f"{round(item["pick_rate"] * 100)}%"}</td></tr>'
                    for item in data["comparison"]
                )
                st.markdown(
                    '<table class="pp-data-table"><thead><tr><th>Forecast source</th><th>Matches</th>'
                    f'<th>Log loss</th><th>Top picks right</th></tr></thead><tbody>{rows}</tbody></table>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown('<p class="pp-muted">There are not enough graded matches for a comparison.</p>',
                            unsafe_allow_html=True)
    tracker = data.get("tracker")
    if tracker:
        with st.container(border=True, key="panel-tracker"):
            st.markdown(
                '<h2 class="pp-panel-title">Prediction tracker</h2>'
                f'<p class="pp-panel-caption">{tracker["snapshots"]} immutable forecast snapshots; '
                f'{_esc(tracker["pattern_status"])}</p>',
                unsafe_allow_html=True,
            )
            if tracker.get("market_status"):
                rows = "".join(
                    f'<tr><td>{_esc(market["market"])}</td><td>{market["n"]}</td>'
                    f'<td>{"—" if market.get("avg_logloss") is None else f"{market["avg_logloss"]:.3f}"}</td>'
                    f'<td>{_esc(market["status"])}</td></tr>'
                    for market in tracker["market_status"]
                )
                st.markdown(
                    '<table class="pp-data-table"><thead><tr><th>Market</th><th>Matches</th>'
                    f'<th>Avg. log loss</th><th>Status</th></tr></thead><tbody>{rows}</tbody></table>',
                    unsafe_allow_html=True,
                )
            if tracker.get("patterns"):
                patterns = "".join(
                    f'<p class="pp-tracker-note"><strong>{_esc(pattern["band"])}:</strong> '
                    f'{_esc(pattern["observation"])}</p>'
                    for pattern in tracker["patterns"]
                )
                st.markdown(patterns, unsafe_allow_html=True)
            else:
                st.markdown('<p class="pp-muted">No pattern has enough graded matches to summarize yet.</p>',
                            unsafe_allow_html=True)
    with st.container(border=True, key="panel-goals"):
        st.markdown(
            '<h2 class="pp-panel-title">Goals per match by league</h2>'
            '<p class="pp-panel-caption">Based on recorded completed matches in the local results '
            'history.</p>',
            unsafe_allow_html=True,
        )
        if data["leagues"]:
            stats = "".join(
                f'<div class="pp-league-stat"><span>{_esc(league["league_name"])}</span>'
                f'<strong>{league["goals_per_match"]:.2f}</strong></div>'
                for league in data["leagues"]
            )
            st.markdown(f'<div class="pp-league-stats">{stats}</div>', unsafe_allow_html=True)
        else:
            st.markdown('<p class="pp-muted">No completed match history is available.</p>',
                        unsafe_allow_html=True)


_initial_state()
_styles()
_render_sidebar()

if not DB_PATH.exists():
    st.error("The match database is missing. Run the daily model refresh workflow and redeploy.")
    st.stop()

_render_header()
if st.session_state.page == "Matches":
    _render_matches()
elif st.session_state.page == "This week":
    _render_weekly()
elif st.session_state.page == "Results":
    _render_results()
else:
    _render_insights()

st.markdown(
    '<div class="pp-footer">Times in UTC · Forecasts are statistical estimates, not betting advice. 18+ only.</div>',
    unsafe_allow_html=True,
)
