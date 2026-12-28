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
    api_insights,
    api_match,
    api_matches,
    api_result_days,
    api_results,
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


@st.cache_data(ttl=300, show_spinner="Loading fixtures and forecasts...")
def load_dashboard(day: str) -> dict:
    return api_matches(day)


@st.cache_data(ttl=300, show_spinner="Loading match details...")
def load_match_details(match_id: int) -> dict:
    return api_match(match_id)


@st.cache_data(ttl=300, show_spinner="Loading results...")
def load_result_days() -> list[dict]:
    return api_result_days()


@st.cache_data(ttl=300, show_spinner="Loading results...")
def load_results(day: str) -> dict:
    return api_results(day)


@st.cache_data(ttl=300, show_spinner="Loading insights...")
def load_insights(source: str) -> dict:
    return api_insights(source)


def _styles() -> None:
    theme = st.session_state.get("theme", "dark")
    if theme == "light":
        colors = """
          --bg: #f4f5f7; --surface: #ffffff; --surface-2: #eceef2;
          --line: #e2e5ea; --ink: #1c2330; --muted: #4f5a6d;
          --accent: #2750e6; --accent-soft: #e6ecfd;
        """
    else:
        colors = """
          --bg: #0e1116; --surface: #151a21; --surface-2: #1c222b;
          --line: #303844; --ink: #e8ecf2; --muted: #b0bac9;
          --accent: #7fa2ff; --accent-soft: #1b2540;
        """
    st.markdown(
        f"""
        <style>
          :root {{ color-scheme: {theme}; {colors} --hit: #4cc38a; --miss: #ff7b72; }}
          * {{ box-sizing: border-box; }}
          .stApp, [data-testid="stAppViewContainer"] {{ background: var(--bg); color: var(--ink); }}
          [data-testid="stHeader"] {{ background: transparent; }}
          [data-testid="stToolbarActions"], [data-testid="stAppDeployButton"], [data-testid="stMainMenu"],
          [data-testid="stStatusWidget"], footer {{ display: none; }}
          [data-testid="stMain"] {{ padding-top: 0; }}
          [data-testid="stMainBlockContainer"] {{ max-width: none; padding: 24px 36px 48px; }}
          [data-testid="stSidebar"] {{ min-width: 264px; max-width: 264px; background: var(--surface); border-right: 1px solid var(--line); }}
          [data-testid="stSidebar"] [data-testid="stSidebarContent"] {{ padding: 44px 16px 28px; }}
          [data-testid="stSidebar"] [data-testid="stSidebarHeader"] {{ position: absolute; top: 30px; right: 12px; z-index: 3; width: 44px; height: 44px; margin: 0; padding: 0; }}
          [data-testid="stSidebar"] [data-testid="stLogoSpacer"] {{ display: none; }}
          [data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button {{ width: 44px; height: 44px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); color: var(--muted); }}
          [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {{ color: var(--muted); }}
          h1, h2, h3 {{ color: var(--ink); letter-spacing: -.035em; }}
          h1 {{ margin: 0 0 16px; font-size: 24px; font-weight: 650; }}
          h2 {{ font-size: 18px; font-weight: 650; }}
          h3 {{ font-size: 15px; font-weight: 650; }}
          p, label, [data-testid="stCaptionContainer"] {{ color: var(--muted); }}
          div[data-testid="stButton"] > button {{
            min-height: 44px; border: 1px solid var(--line); border-radius: 10px;
            background: var(--surface); color: var(--muted); font-weight: 550;
            transition: background 150ms ease-out, border-color 150ms ease-out, color 150ms ease-out;
          }}
          div[data-testid="stButton"] > button:hover {{ border-color: var(--accent); color: var(--ink); }}
          div[data-testid="stButton"] > button[kind="primary"] {{
            border-color: var(--accent); background: var(--accent-soft); color: var(--accent);
          }}
          [data-testid="stVerticalBlockBorderWrapper"] {{ border-color: var(--line); border-radius: 14px; background: var(--surface); }}
          [data-testid="stExpander"] {{ margin: 8px 0; border: 0; border-bottom: 1px solid var(--line); border-radius: 0; }}
          [data-testid="stExpander"] summary {{ color: var(--ink); font-weight: 650; }}
          [data-testid="stTabs"] button {{ color: var(--muted); }}
          [data-testid="stTabs"] button[aria-selected="true"] {{ color: var(--accent); }}
          [data-testid="stMetric"] {{ padding: 14px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }}
          [data-testid="stMetricLabel"] {{ color: var(--muted); }}
          [data-testid="stMetricValue"] {{ color: var(--ink); }}
          [data-testid="stProgressBar"] > div {{ background: var(--surface-2); }}
          [data-testid="stProgressBar"] > div > div {{ background: var(--accent); }}
          [data-testid="stDataFrame"] {{ border: 1px solid var(--line); border-radius: 10px; }}
          .pp-brand {{ margin: 0 0 40px 4px; color: var(--ink); font-size: 21px; font-weight: 750; letter-spacing: -.05em; }}
          .pp-rail-note {{ position: fixed; bottom: 20px; left: 32px; color: var(--muted); font-size: 12px; }}
          .pp-header {{ display: flex; align-items: center; justify-content: space-between; gap: 16px; margin: 0; }}
          .pp-header-brand {{ color: var(--ink); font-size: 15px; font-weight: 700; }}
          .pp-header-copy {{ margin-top: 2px; color: var(--muted); font-size: 12px; }}
          .pp-time {{ color: var(--muted); font-size: 12px; white-space: nowrap; }}
          .st-key-theme-toggle div[data-testid="stButton"] > button {{ width: 44px; height: 44px; margin-left: auto; border-radius: 10px; font-size: 18px; }}
          [class*="st-key-date-arrow-"] div[data-testid="stButton"] > button {{ min-width: 44px; padding: 0; font-size: 20px; }}
          [class*="st-key-date-chip-"] div[data-testid="stButton"] > button {{ min-height: 56px; border-color: transparent; background: transparent; line-height: 1.3; }}
          [class*="st-key-date-chip-"] div[data-testid="stButton"] > button[kind="primary"] {{ border-color: transparent; border-radius: 10px; background: var(--accent-soft); color: var(--accent); }}
          [class*="st-key-date-chip-"] div[data-testid="stButton"] > button:hover {{ background: var(--surface-2); }}
          [class*="st-key-league-chip-"] {{ min-height: 44px; padding: 2px 7px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); }}
          [class*="st-key-league-chip-"] [data-testid="stHorizontalBlock"] {{ gap: 2px; }}
          [class*="st-key-league-chip-"] div[data-testid="stButton"] > button {{ min-height: 38px; padding: 0 3px; border-color: transparent; background: transparent; white-space: nowrap; }}
          [class*="st-key-league-chip-"]:has(button[kind="primary"]) {{ border-color: var(--accent); background: var(--accent-soft); }}
          [class*="st-key-league-chip-"]:has(button[kind="primary"]) div[data-testid="stButton"] > button {{ color: var(--accent); }}
          .st-key-matches-gap {{ min-height: 40px; }}
          [class*="st-key-nav-"] div[data-testid="stButton"] > button {{ justify-content: flex-start; min-height: 58px; border-color: transparent; background: transparent; text-align: left; }}
          [class*="st-key-nav-"] div[data-testid="stButton"] > button[kind="primary"] {{ border-color: transparent; background: var(--accent-soft); color: var(--accent); }}
          [class*="st-key-match-row-"] {{ position: relative; isolation: isolate; min-height: 82px; padding: 10px 0; border-bottom: 1px solid var(--line); }}
          [class*="st-key-match-row-"] [class*="st-key-select-match-"] {{ position: absolute; inset: 0; z-index: 2; width: 100%; height: 100%; }}
          [class*="st-key-match-row-"] [data-testid="stButton"] {{ width: 100%; height: 100%; margin: 0; }}
          [class*="st-key-match-row-"] [data-testid="stButton"] button {{ position: absolute; inset: 0; width: 100%; height: 100%; min-height: 100%; border: 0; border-radius: 8px; background: transparent; color: transparent; opacity: 0; cursor: pointer; }}
          [class*="st-key-match-row-"]:has(button[kind="primary"]) {{ background: var(--accent-soft); }}
          [class*="st-key-match-row-"]:hover {{ background: var(--surface-2); }}
          [class*="st-key-match-details-pane"] {{ position: sticky; top: 24px; align-self: flex-start; max-height: calc(100vh - 48px); overflow-y: auto; }}
          .pp-row-arrow {{ color: var(--muted); font-size: 15px; text-align: center; }}
          .pp-match-heading {{ margin: 22px 0 12px; }}
          .pp-empty {{ padding: 24px 0; }}
          .pp-empty strong {{ display: block; color: var(--ink); font-size: 15px; font-weight: 650; }}
          .pp-empty span {{ display: block; margin-top: 5px; color: var(--muted); }}
          .pp-team {{ display: flex; align-items: center; gap: 8px; min-width: 0; color: var(--ink); font-weight: 600; }}
          .pp-team img {{ flex: 0 0 28px; width: 28px; height: 28px; object-fit: contain; }}
          .pp-badge {{ display: inline-grid; flex: 0 0 28px; place-items: center; width: 28px; height: 28px; overflow: hidden; border: 1px solid var(--line); border-radius: 50%; background: var(--surface-2); color: var(--ink); font-size: 9px; font-weight: 700; }}
          .pp-badge img {{ width: 100%; height: 100%; object-fit: contain; }}
          .pp-prob {{ display: grid; gap: 5px; }}
          .pp-prob-values {{ display: flex; justify-content: space-between; gap: 8px; color: var(--muted); font-size: 10px; }}
          .pp-prob-values .pp-pick {{ color: var(--accent); font-weight: 700; }}
          .pp-prob-track {{ display: flex; height: 8px; overflow: hidden; border-radius: 999px; background: var(--surface-2); }}
          .pp-prob-track span {{ background: #858f9e; }}
          .pp-prob-track span.pp-segment-pick {{ background: var(--accent); }}
          .pp-weekly-header {{ display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.65fr); align-items: center; gap: 24px; margin-bottom: 20px; }}
          .pp-weekly-title {{ color: var(--ink); font-size: 25px; font-weight: 750; letter-spacing: -.04em; }}
          .pp-weekly-copy {{ margin-top: 5px; color: var(--muted); font-size: 12px; }}
          .pp-weekly-date {{ margin-top: 5px; color: var(--muted); font-size: 11px; }}
          .pp-weekly-metrics {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }}
          .pp-weekly-metric {{ display: grid; grid-template-columns: 40px minmax(0, 1fr); grid-template-rows: auto auto; align-items: center; gap: 2px 12px; min-height: 82px; padding: 13px 15px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }}
          .pp-weekly-metric-icon {{ display: grid; grid-row: 1 / span 2; place-items: center; width: 40px; height: 40px; border-radius: 50%; background: var(--accent-soft); color: var(--accent); }}
          .pp-weekly-metric-icon svg {{ width: 21px; height: 21px; fill: none; stroke: currentColor; stroke-width: 1.8; }}
          .pp-weekly-metric-label {{ color: var(--muted); font-size: 10px; line-height: 1.35; }}
          .pp-weekly-metric-value {{ color: var(--ink); font-size: 20px; font-weight: 750; font-variant-numeric: tabular-nums; }}
          [class*="st-key-weekly-filter-row"] {{ margin-bottom: 14px; padding-bottom: 14px; border-bottom: 1px solid var(--line); }}
          [class*="st-key-weekly-filter-chip-"] div[data-testid="stButton"] > button {{ min-height: 40px; padding: 0 10px; border-radius: 999px; font-size: 11px; white-space: nowrap; }}
          [class*="st-key-weekly-filter-chip-"] div[data-testid="stButton"] > button[kind="primary"] {{ border-color: var(--accent); background: var(--accent); color: #fff; }}
          .pp-weekly-table-head, .pp-weekly-row-summary {{ display: grid; grid-template-columns: minmax(142px, .75fr) minmax(0, 2fr) minmax(110px, .65fr) 72px 18px; align-items: center; gap: 14px; }}
          .pp-weekly-table-head {{ padding: 0 18px 9px; color: var(--muted); font-size: 10px; font-weight: 650; letter-spacing: .04em; text-transform: uppercase; }}
          .pp-weekly-league {{ overflow: hidden; margin-top: 10px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }}
          .pp-weekly-league > summary {{ display: flex; align-items: center; gap: 9px; min-height: 48px; padding: 0 15px; background: var(--surface-2); cursor: pointer; list-style: none; }}
          .pp-weekly-league > summary::-webkit-details-marker, .pp-weekly-match > summary::-webkit-details-marker {{ display: none; }}
          .pp-weekly-league > summary img {{ flex: 0 0 23px; width: 23px; height: 23px; object-fit: contain; }}
          .pp-weekly-league-name {{ color: var(--ink); font-size: 13px; font-weight: 700; }}
          .pp-weekly-league-count {{ color: var(--muted); font-size: 12px; }}
          .pp-weekly-chevron {{ width: 16px; height: 16px; margin-left: auto; color: var(--muted); transition: transform 160ms ease-out; }}
          .pp-weekly-league[open] > summary .pp-weekly-chevron, .pp-weekly-match[open] > summary .pp-weekly-chevron {{ transform: rotate(180deg); }}
          .pp-weekly-rows {{ border-top: 1px solid var(--line); }}
          .pp-weekly-match {{ border-bottom: 1px solid var(--line); }}
          .pp-weekly-match:last-child {{ border-bottom: 0; }}
          .pp-weekly-row-summary {{ min-height: 64px; padding: 8px 18px; cursor: pointer; list-style: none; }}
          .pp-weekly-row-summary:hover {{ background: color-mix(in srgb, var(--surface-2) 55%, transparent); }}
          .pp-weekly-date-cell {{ color: var(--muted); font-size: 12px; white-space: nowrap; }}
          .pp-weekly-match-teams {{ display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 10px; min-width: 0; }}
          .pp-weekly-team {{ display: flex; align-items: center; gap: 7px; min-width: 0; color: var(--ink); font-size: 12px; font-weight: 650; }}
          .pp-weekly-team > span:last-child {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
          .pp-weekly-away {{ justify-content: flex-start; }}
          .pp-weekly-vs {{ color: var(--muted); font-size: 11px; }}
          .pp-weekly-prediction {{ width: fit-content; padding: 5px 11px; border: 1px solid var(--accent); border-radius: 8px; background: var(--accent-soft); color: var(--accent); font-size: 11px; font-weight: 700; text-align: center; white-space: nowrap; }}
          .pp-weekly-probability {{ color: var(--accent); font-size: 15px; font-weight: 750; font-variant-numeric: tabular-nums; text-align: right; }}
          .pp-weekly-row-details {{ display: grid; grid-template-columns: minmax(0, 1fr) minmax(220px, .8fr); align-items: center; gap: 18px; padding: 14px 18px; border-top: 1px solid var(--line); background: color-mix(in srgb, var(--surface-2) 42%, var(--surface)); }}
          .pp-weekly-h2h-heading {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 8px; margin-bottom: 8px; }}
          .pp-weekly-h2h-heading strong {{ color: var(--ink); font-size: 12px; }}
          .pp-weekly-h2h-heading span {{ color: var(--muted); font-size: 10px; }}
          .pp-weekly-h2h-stats {{ display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); gap: 10px; }}
          .pp-weekly-h2h-stats > div {{ display: grid; gap: 2px; min-width: 0; }}
          .pp-weekly-h2h-stats > div:nth-child(2) {{ text-align: center; }}
          .pp-weekly-h2h-stats > div:last-child {{ text-align: right; }}
          .pp-weekly-h2h-stats span {{ overflow: hidden; color: var(--muted); font-size: 10px; text-overflow: ellipsis; white-space: nowrap; }}
          .pp-weekly-h2h-stats strong {{ color: var(--ink); font-size: 12px; font-variant-numeric: tabular-nums; }}
          .pp-weekly-forecast-copy {{ color: var(--muted); font-size: 10px; }}
          .pp-weekly-forecast-copy strong {{ color: var(--ink); }}
          .pp-detail-team {{ display: grid; justify-items: center; gap: 8px; color: var(--ink); font-weight: 650; text-align: center; }}
          .pp-detail-team .pp-badge {{ width: 44px; height: 44px; }}
          [class*="st-key-match-detail-hero"] {{ margin: 12px 0 18px; padding: 18px 16px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }}
          .pp-detail-explanation {{ margin: 18px 0 0; color: var(--muted); font-size: 13px; line-height: 1.55; }}
          .pp-detail-stat-label {{ color: var(--muted); font-size: 11px; }}
          .pp-detail-stat-value {{ margin-top: 4px; color: var(--ink); font-size: 20px; font-weight: 650; }}
          .pp-score {{ color: var(--ink); font-size: 24px; font-weight: 750; font-variant-numeric: tabular-nums; text-align: center; }}
          .pp-form-panel {{ overflow: hidden; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }}
          .pp-form-heading {{ display: flex; align-items: center; gap: 9px; padding: 14px 16px 0; color: var(--ink); font-size: 15px; font-weight: 700; }}
          .pp-form-heading svg {{ width: 20px; height: 20px; fill: var(--accent); }}
          .pp-form-teams {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); margin: 14px 0 16px; }}
          .pp-form-team {{ display: grid; justify-items: center; align-content: start; gap: 8px; min-width: 0; padding: 0 12px; text-align: center; }}
          .pp-form-team + .pp-form-team {{ border-left: 1px solid var(--line); }}
          .pp-form-team-name {{ overflow: hidden; max-width: 100%; color: var(--ink); font-size: 14px; font-weight: 650; text-overflow: ellipsis; white-space: nowrap; }}
          .pp-form-results {{ display: flex; align-items: center; gap: 6px; max-width: 100%; }}
          .pp-form-result {{ display: grid; flex: 0 0 28px; place-items: center; width: 28px; height: 28px; border-radius: 50%; background: #64748b; color: #fff; font-size: 11px; font-weight: 700; }}
          .pp-form-win {{ background: #15803d; }}
          .pp-form-loss {{ background: #dc2626; }}
          .pp-form-sequence {{ color: var(--muted); font-size: 12px; font-variant-numeric: tabular-nums; letter-spacing: .02em; }}
          .pp-form-empty {{ color: var(--muted); font-size: 12px; }}
          .pp-form-stats {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); overflow: hidden; border-top: 1px solid var(--line); background: var(--surface-2); }}
          .pp-form-stat {{ display: flex; align-items: center; justify-content: center; gap: 10px; min-width: 0; min-height: 72px; padding: 10px 12px; }}
          .pp-form-stat + .pp-form-stat {{ border-left: 1px solid var(--line); }}
          .pp-form-stat svg {{ flex: 0 0 27px; width: 27px; height: 27px; color: var(--accent); fill: none; stroke: currentColor; stroke-linecap: round; stroke-linejoin: round; stroke-width: 1.8; }}
          .pp-form-stat:first-child svg {{ fill: var(--accent); stroke: none; }}
          .pp-form-stat-copy {{ display: grid; gap: 1px; min-width: 0; }}
          .pp-form-stat-label {{ overflow: hidden; color: var(--muted); font-size: 11px; text-overflow: ellipsis; white-space: nowrap; }}
          .pp-form-stat-value {{ color: var(--ink); font-size: 17px; font-weight: 700; font-variant-numeric: tabular-nums; white-space: nowrap; }}
          .pp-h2h-title {{ margin: 22px 0 10px; color: var(--ink); font-size: 14px; font-weight: 650; }}
          .pp-h2h-list {{ display: grid; gap: 8px; }}
          .pp-h2h-row {{ display: grid; grid-template-columns: 76px minmax(0, 1fr) auto; align-items: center; gap: 10px; min-height: 52px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); color: var(--ink); font-size: 12px; }}
          .pp-h2h-row time {{ color: var(--muted); font-size: 11px; }}
          .pp-h2h-teams {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
          .pp-h2h-score {{ font-size: 14px; font-weight: 700; font-variant-numeric: tabular-nums; }}
          .pp-results-title {{ display: flex; align-items: center; gap: 12px; }}
          .pp-results-title svg {{ flex: 0 0 34px; width: 34px; height: 34px; fill: var(--hit); }}
          .pp-results-title h1 {{ margin: 0; color: var(--ink); font-size: 24px; font-weight: 750; }}
          .pp-results-title p {{ margin-top: 2px; color: var(--muted); font-size: 12px; }}
          .pp-results-kpis {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin: 14px 0 18px; }}
          .pp-results-kpi {{ display: flex; align-items: center; gap: 13px; min-width: 0; min-height: 112px; padding: 16px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }}
          .pp-results-kpi svg {{ flex: 0 0 30px; width: 30px; height: 30px; fill: none; stroke: currentColor; stroke-linecap: round; stroke-linejoin: round; stroke-width: 2; }}
          .pp-results-kpi > div {{ display: grid; min-width: 0; }}
          .pp-results-kpi strong {{ color: var(--ink); font-size: 25px; font-weight: 750; font-variant-numeric: tabular-nums; line-height: 1.15; }}
          .pp-results-kpi span {{ margin-top: 5px; color: var(--muted); font-size: 12px; }}
          .pp-results-kpi small {{ margin-top: 4px; font-size: 10px; font-weight: 650; }}
          .pp-results-trophy {{ color: #f4c542; fill: #f4c542 !important; stroke: none !important; }}
          .pp-results-hit {{ color: var(--hit); fill: var(--hit) !important; }}
          .pp-results-hit path {{ stroke: var(--surface); }}
          .pp-results-miss {{ color: var(--miss); stroke-width: 3 !important; }}
          .pp-results-trend-icon {{ color: var(--hit); }}
          .pp-results-positive {{ color: var(--hit) !important; }}
          .pp-results-negative {{ color: var(--miss) !important; }}
          .pp-results-charts {{ display: grid; grid-template-columns: minmax(0, 1.85fr) minmax(280px, 1fr); gap: 16px; }}
          .pp-results-panel {{ min-width: 0; min-height: 320px; padding: 18px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }}
          .pp-results-panel h3 {{ margin: 0; color: var(--ink); font-size: 15px; font-weight: 700; }}
          .pp-results-chart-heading {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 12px; }}
          .pp-results-legend {{ display: flex; flex-wrap: wrap; gap: 14px; color: var(--muted); font-size: 11px; }}
          .pp-results-legend span {{ display: inline-flex; align-items: center; gap: 6px; }}
          .pp-results-dot {{ display: inline-block; flex: 0 0 10px; width: 10px; height: 10px; border-radius: 50%; background: var(--hit); }}
          .pp-results-miss-dot {{ background: var(--miss); }}
          .pp-results-target {{ display: inline-block; width: 18px; border-top: 2px dashed var(--muted); }}
          .pp-results-svg {{ display: block; width: 100%; height: auto; overflow: visible; }}
          .pp-results-grid {{ stroke: var(--line); stroke-width: 1; }}
          .pp-results-target-line {{ stroke: var(--muted); stroke-dasharray: 6 5; stroke-width: 1.5; }}
          .pp-results-line {{ fill: none; stroke: var(--hit); stroke-linecap: round; stroke-linejoin: round; stroke-width: 3; }}
          .pp-results-point {{ fill: var(--surface); stroke: var(--hit); stroke-width: 2.5; }}
          .pp-results-axis-label {{ fill: var(--muted); font-family: inherit; font-size: 11px; }}
          .pp-results-latest {{ fill: var(--ink); font-family: inherit; font-size: 12px; font-weight: 700; }}
          .pp-results-breakdown {{ display: grid; grid-template-columns: minmax(128px, 1fr) minmax(96px, .75fr); align-items: center; gap: 14px; min-height: 245px; }}
          .pp-results-donut {{ display: grid; place-items: center; width: min(100%, 178px); aspect-ratio: 1; padding: 16px; border-radius: 50%; }}
          .pp-results-donut-inner {{ display: grid; align-content: center; justify-items: center; width: 100%; height: 100%; border-radius: 50%; background: var(--surface); }}
          .pp-results-donut strong {{ color: var(--ink); font-size: 23px; font-weight: 750; font-variant-numeric: tabular-nums; }}
          .pp-results-donut small {{ color: var(--muted); font-size: 11px; }}
          .pp-results-breakdown-legend {{ display: grid; gap: 18px; }}
          .pp-results-breakdown-legend > div {{ display: flex; align-items: flex-start; gap: 9px; }}
          .pp-results-breakdown-legend > div > span {{ display: grid; gap: 3px; color: var(--muted); font-size: 12px; }}
          .pp-results-breakdown-legend strong {{ color: var(--ink); font-size: 12px; font-weight: 650; }}
          .pp-results-match-title {{ display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin: 28px 0 10px; }}
          .pp-results-match-title h3 {{ color: var(--ink); font-size: 17px; font-weight: 700; }}
          .pp-results-match-title span {{ color: var(--muted); font-size: 12px; }}
          .pp-muted {{ color: var(--muted); font-size: 12px; }}
          .pp-pick-right {{ color: var(--hit); font-weight: 650; }}
          .pp-pick-missed {{ color: var(--miss); font-weight: 650; }}
          .pp-footer {{ margin-top: 48px; padding-top: 14px; border-top: 1px solid var(--line); color: var(--muted); font-size: 11px; }}
          @media (max-width: 1023px) {{
            [data-testid="stSidebar"] {{ min-width: 220px; max-width: 220px; }}
            [data-testid="stMainBlockContainer"] {{ padding: 20px 24px 40px; }}
          }}
          @media (max-width: 760px) {{
            [data-testid="stSidebar"] {{ min-width: 0; max-width: none; }}
            [data-testid="stMainBlockContainer"] {{ padding: 10px 16px 28px; }}
            h1 {{ margin-bottom: 10px; font-size: 24px; }}
            .st-key-app-header [data-testid="stHorizontalBlock"] {{
              flex-wrap: nowrap !important; align-items: center; gap: 8px;
            }}
            .st-key-app-header [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
              width: auto !important; min-width: 0 !important; flex: 1 1 0% !important;
            }}
            .st-key-app-header [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:last-child {{
              flex: 0 0 auto !important;
            }}
            .st-key-app-header .pp-time {{ font-size: 11px; }}
            .st-key-matches-title {{ display: none; }}
            .pp-mobile-summary {{
              display: grid; grid-template-columns: minmax(0, 1fr) auto auto; align-items: center;
              gap: 12px; margin: 14px 0 12px; padding: 13px 14px;
              border: 1px solid var(--line); border-radius: 15px; background: var(--surface);
            }}
            .pp-mobile-summary-label {{ color: var(--accent); font-size: 10px; font-weight: 750; letter-spacing: .08em; text-transform: uppercase; }}
            .pp-mobile-summary-title {{ margin-top: 2px; color: var(--ink); font-size: 19px; font-weight: 750; letter-spacing: -.035em; }}
            .pp-mobile-summary-date {{ margin-top: 2px; color: var(--muted); font-size: 10px; }}
            .pp-mobile-summary-stat {{ padding-left: 11px; border-left: 1px solid var(--line); }}
            .pp-mobile-summary-stat strong {{ display: block; color: var(--ink); font-size: 18px; font-weight: 750; line-height: 1.1; }}
            .pp-mobile-summary-stat span {{ color: var(--muted); font-size: 9px; white-space: nowrap; }}
            .st-key-date-strip [data-testid="stHorizontalBlock"] {{
              display: grid !important; grid-template-columns: 38px repeat(3, minmax(0, 1fr)) 38px;
              align-items: center; gap: 5px; overflow: hidden;
            }}
            .st-key-date-strip [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
              width: auto !important; min-width: 0 !important; flex: none !important;
            }}
            .st-key-date-strip [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(n+5):nth-child(-n+8) {{
              display: none;
            }}
            .st-key-date-strip [class*="st-key-date-arrow-"] div[data-testid="stButton"] > button {{
              min-width: 36px; min-height: 44px;
            }}
            .st-key-date-strip [class*="st-key-date-chip-"] div[data-testid="stButton"] > button {{
              min-height: 52px; padding: 4px 2px; font-size: 11px;
            }}
            .st-key-league-filter-row [data-testid="stHorizontalBlock"] {{
              flex-wrap: nowrap !important; gap: 7px; overflow-x: auto; padding: 2px 1px 7px;
              scrollbar-width: none;
            }}
            .st-key-league-filter-row [data-testid="stHorizontalBlock"]::-webkit-scrollbar {{ display: none; }}
            .st-key-league-filter-row [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
              width: auto !important; min-width: max-content !important; flex: 0 0 auto !important;
            }}
            .st-key-league-filter-row [class*="st-key-league-chip-"] {{ min-width: max-content; }}
            .st-key-fixture-heading-row [data-testid="stHorizontalBlock"] {{
              flex-wrap: nowrap !important; align-items: baseline; gap: 8px;
            }}
            .st-key-fixture-heading-row [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
              width: auto !important; min-width: 0 !important; flex: 1 1 auto !important;
            }}
            .st-key-fixture-heading-row [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:last-child {{
              flex: 0 0 auto !important;
            }}
            [class*="st-key-match-row-"] [data-testid="stHorizontalBlock"] {{
              display: grid !important; grid-template-columns: 48px minmax(0, 1fr) minmax(94px, .82fr) 10px;
              align-items: center; gap: 6px; flex-wrap: nowrap !important;
            }}
            [class*="st-key-match-row-"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
              width: auto !important; min-width: 0 !important; flex: none !important;
            }}
            [class*="st-key-match-row-"] {{ min-height: 76px; padding: 8px 0; }}
            [class*="st-key-match-row-"] .pp-team {{ gap: 5px; font-size: 11px; }}
            [class*="st-key-match-row-"] .pp-team img,
            [class*="st-key-match-row-"] .pp-badge {{ flex-basis: 24px; width: 24px; height: 24px; }}
            [class*="st-key-match-row-"] .pp-prob-values {{ gap: 3px; font-size: 9px; }}
            [class*="st-key-match-row-"] .pp-row-arrow {{ font-size: 13px; }}
            .pp-header-copy {{ display: none; }}
            .pp-rail-note {{ display: none; }}
            .pp-form-team {{ gap: 7px; padding: 0 6px; }}
            .pp-form-results {{ gap: 4px; }}
            .pp-form-result {{ flex-basis: 24px; width: 24px; height: 24px; font-size: 10px; }}
            .pp-form-stat {{ justify-content: flex-start; gap: 7px; min-height: 64px; padding: 8px 7px; }}
            .pp-form-stat svg {{ flex-basis: 21px; width: 21px; height: 21px; }}
            .pp-form-stat-value {{ font-size: 14px; }}
            .pp-form-stat-label {{ font-size: 10px; }}
            .pp-h2h-row {{ grid-template-columns: 62px minmax(0, 1fr) auto; gap: 7px; padding: 8px; font-size: 11px; }}
            .pp-results-kpis {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }}
            .pp-results-title {{ gap: 8px; }}
            .pp-results-title svg {{ flex-basis: 27px; width: 27px; height: 27px; }}
            .pp-results-title h1 {{ font-size: 21px; }}
            .pp-results-title p {{ font-size: 11px; }}
            .pp-results-kpi {{ gap: 9px; min-height: 90px; padding: 11px; border-radius: 12px; }}
            .pp-results-kpi svg {{ flex-basis: 24px; width: 24px; height: 24px; }}
            .pp-results-kpi strong {{ font-size: 21px; }}
            .pp-results-kpi span {{ font-size: 10px; }}
            .pp-results-charts {{ grid-template-columns: minmax(0, 1fr); gap: 10px; }}
            .pp-results-panel {{ min-height: 0; padding: 14px; border-radius: 12px; }}
            .pp-results-breakdown {{ grid-template-columns: 150px minmax(0, 1fr); min-height: 190px; }}
            .pp-weekly-header {{ grid-template-columns: minmax(0, 1fr); gap: 16px; }}
            .pp-weekly-title {{ font-size: 21px; }}
            .pp-weekly-metrics {{ gap: 8px; }}
            .pp-weekly-metric {{ grid-template-columns: 30px minmax(0, 1fr); gap: 2px 8px; min-height: 72px; padding: 10px; }}
            .pp-weekly-metric-icon {{ width: 30px; height: 30px; }}
            .pp-weekly-metric-icon svg {{ width: 18px; height: 18px; }}
            .pp-weekly-metric-value {{ font-size: 16px; }}
            [class*="st-key-weekly-filter-row"] {{ overflow-x: auto; }}
            [class*="st-key-weekly-filter-row"] [data-testid="stHorizontalBlock"] {{ min-width: 700px; }}
            .pp-weekly-table-head {{ display: none; }}
            .pp-weekly-row-summary {{ grid-template-columns: minmax(0, 1fr) auto; grid-template-areas: "match chevron" "date prediction" "probability probability"; gap: 8px 10px; padding: 12px; }}
            .pp-weekly-date-cell {{ grid-area: date; font-size: 10px; }}
            .pp-weekly-match-teams {{ grid-area: match; gap: 6px; }}
            .pp-weekly-team {{ gap: 5px; font-size: 10px; }}
            .pp-weekly-vs {{ font-size: 9px; }}
            .pp-weekly-prediction {{ grid-area: prediction; justify-self: end; padding: 4px 8px; font-size: 10px; }}
            .pp-weekly-probability {{ grid-area: probability; justify-self: start; font-size: 13px; }}
            .pp-weekly-chevron {{ grid-area: chevron; }}
            .pp-weekly-row-details {{ grid-template-columns: minmax(0, 1fr); gap: 14px; padding: 12px; }}
            .pp-weekly-h2h-stats {{ gap: 7px; }}
            .pp-results-donut {{ width: 140px; padding: 13px; }}
            .pp-results-donut strong {{ font-size: 20px; }}
          }}
          @media (min-width: 761px) {{
            .pp-mobile-summary {{ display: none; }}
          }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _safe(value: str | None) -> str:
    return html.escape(value or "", quote=True)


def _number(value: float | int | None, digits: int = 2) -> str:
    return f"{value:.{digits}f}" if value is not None else "—"


def _form_team_markup(name: str, form: list[str]) -> str:
    if not form:
        return (
            f'<div class="pp-form-team"><strong class="pp-form-team-name">{_safe(name)}</strong>'
            '<span class="pp-form-empty">No recent results on record.</span></div>'
        )
    results = "".join(
        f'<span class="pp-form-result {"pp-form-win" if result == "W" else "pp-form-loss" if result == "L" else ""}" '
        f'title="{"Win" if result == "W" else "Loss" if result == "L" else "Draw"}">{_safe(result)}</span>'
        for result in form
    )
    return (
        f'<div class="pp-form-team"><strong class="pp-form-team-name">{_safe(name)}</strong>'
        f'<div class="pp-form-results" role="img" aria-label="{_safe(name)} recent form: {_safe(", ".join(form))}">'
        f'{results}</div><span class="pp-form-sequence">{_safe("-".join(form))}</span></div>'
    )


def _badge(name: str, crest: str | None, large: bool = False) -> str:
    size_class = " pp-badge-large" if large else ""
    content = f'<img src="{_safe(crest)}" alt="">' if crest else _safe(_team_initials(name))
    return f'<span class="pp-badge{size_class}" aria-hidden="true">{content}</span>'


def _probability_bar(forecast: dict | None) -> None:
    if not forecast:
        st.caption("No forecast available.")
        return
    home, draw, away = (forecast[key] for key in ("p_home", "p_draw", "p_away"))
    pick = forecast["pick"]
    values = (home, draw, away)
    labels = (("H", "Home", home), ("D", "Draw", draw), ("A", "Away", away))
    values_html = "".join(
        f'<span class="{"pp-pick" if code == pick else ""}">{label} '
        f"<strong>{value:.0%}</strong></span>"
        for code, label, value in labels
    )
    widths_html = "".join(
        f'<span class="{"pp-segment-pick" if code == pick else ""}" '
        f'style="width:{value * 100:.2f}%"></span>'
        for code, _, value in labels
    )
    st.markdown(
        f'<div class="pp-prob" role="img" aria-label="Home {home:.0%}, Draw {draw:.0%}, Away {away:.0%}">'
        f'<div class="pp-prob-track">{widths_html}</div><div class="pp-prob-values">{values_html}</div></div>',
        unsafe_allow_html=True,
    )


def _initial_state() -> None:
    st.session_state.setdefault("page", "Matches")
    st.session_state.setdefault("match_date", datetime.now(timezone.utc).date())
    st.session_state.setdefault("selected_league", "all")
    st.session_state.setdefault("selected_match_id", None)
    st.session_state.setdefault("weekly_league_filter", "all")
    st.session_state.setdefault("results_date", None)
    st.session_state.setdefault("insights_source", "live")
    st.session_state.setdefault("theme", "dark")


def _set_page(page: str) -> None:
    st.session_state.page = page


def _set_date(day: date) -> None:
    st.session_state.match_date = day
    st.session_state.selected_match_id = None


def _set_weekly_league_filter(league: str) -> None:
    st.session_state.weekly_league_filter = league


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


def _toggle_theme() -> None:
    st.session_state.theme = "light" if st.session_state.theme == "dark" else "dark"


def _day_label(day: date, today: date) -> str:
    if day == today:
        return "Today"
    if day == today + timedelta(days=1):
        return "Tomorrow"
    return day.strftime("%a")


def _render_date_strip() -> None:
    selected = st.session_state.match_date
    today = datetime.now(timezone.utc).date()
    with st.container(key="date-strip"):
        cells = st.columns([0.35, *([1] * 7), 0.35], vertical_alignment="center")
        with cells[0]:
            with st.container(key="date-arrow-prev"):
                st.button("‹", key="date-prev", help="Previous day", on_click=_set_date,
                          args=(selected - timedelta(days=1),))
        for offset, cell in enumerate(cells[1:8]):
            day = selected + timedelta(days=offset)
            with cell:
                with st.container(key=f"date-chip-{day.isoformat()}"):
                    st.button(
                        f"{_day_label(day, today)}\n{day.strftime('%b')} {day.day}",
                        key=f"date-{day.isoformat()}",
                        type="primary" if day == selected else "secondary",
                        use_container_width=True,
                        on_click=_set_date,
                        args=(day,),
                    )
        with cells[8]:
            with st.container(key="date-arrow-next"):
                st.button("›", key="date-next", help="Next day", on_click=_set_date,
                          args=(selected + timedelta(days=1),))


def _render_league_filter(fixtures: list[dict]) -> None:
    counts: dict[str, int] = {}
    for fixture in fixtures:
        counts[fixture["league"]] = counts.get(fixture["league"], 0) + 1
    choices = [("all", "All", len(fixtures), None)]
    choices.extend(
        (code, league["name"], counts.get(code, 0), league.get("emblem_url"))
        for code, league in LEAGUES.items()
    )
    with st.container(key="league-filter-row"):
        columns = st.columns([0.55, 1.12, 0.82, 0.95, 1.05, 0.82, 1.32, 1.45])
        for (code, name, count, emblem_url), column in zip(choices, columns):
            with column:
                with st.container(key=f"league-chip-{code}"):
                    icon_col, label_col = st.columns([0.22, 1], vertical_alignment="center")
                    if emblem_url:
                        icon_col.markdown(
                            f'<img src="{_safe(emblem_url)}" alt="" width="20" height="20" '
                            'style="object-fit:contain">',
                            unsafe_allow_html=True,
                        )
                    elif code == "all":
                        icon_col.markdown(
                            '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" '
                            'style="fill:none;stroke:currentColor;stroke-width:1.6">'
                            '<circle cx="12" cy="12" r="9"/><path d="m12 7 3 2-1 4h-4l-1-4 3-2zm-6 2 4 2'
                            'm8 0 4-2m-9 7 2 4m7-4-2 4"/></svg>',
                            unsafe_allow_html=True,
                        )
                    label_col.button(
                        f"{name}  {count}",
                        key=f"league-{code}",
                        type="primary" if st.session_state.selected_league == code else "secondary",
                        use_container_width=True,
                        on_click=lambda selected=code: setattr(st.session_state, "selected_league", selected),
                    )


def _render_match_row(match: dict) -> None:
    kickoff = datetime.fromisoformat(match["kickoff_utc"].replace("Z", "+00:00"))
    with st.container(key=f"match-row-{match['id']}"):
        forecast = match.get("forecast")
        is_selected = st.session_state.selected_match_id == match["id"]
        st.button(
            f"Show {match['home']} versus {match['away']} match details",
            key=f"select-match-{match['id']}",
            type="primary" if is_selected else "secondary",
            help="Show match details",
            on_click=lambda selected=match["id"]: setattr(st.session_state, "selected_match_id", selected),
        )
        time_col, teams_col, probs_col, arrow_col = st.columns([0.78, 1.65, 1.35, 0.2], vertical_alignment="center")
        time_col.markdown(
            f'<div><strong>{kickoff:%H:%M}</strong><br><span class="pp-muted">{kickoff:%b} {kickoff.day}</span></div>',
            unsafe_allow_html=True,
        )
        teams_col.markdown(
            f'<div class="pp-team">{_badge(match["home"], match.get("home_crest"))}'
            f'<span>{_safe(match["home"])}</span></div>'
            f'<div class="pp-team" style="margin-top:7px">{_badge(match["away"], match.get("away_crest"))}'
            f'<span>{_safe(match["away"])}</span></div>',
            unsafe_allow_html=True,
        )
        with probs_col:
            _probability_bar(forecast)
        arrow_col.markdown(
            '<div class="pp-row-arrow" aria-hidden="true">›</div>',
            unsafe_allow_html=True,
        )


def _render_validation(details: dict, market: str) -> None:
    validation = details.get("validation", {}).get(market)
    if not validation:
        st.caption("Model validation data is not available yet.")
        return
    status = validation.get("status", "unavailable").replace("_", " ").title()
    st.caption(f"Validation: {status} · {validation.get('n', 0)} matches")


def _render_form_and_h2h(details: dict, home: dict, away: dict) -> None:
    context = details["context"]
    forecast = details.get("forecast") or {}
    avg_goals = (
        f"{_number(context.get('avg_goals_home'), 1)} / "
        f"{_number(context.get('avg_goals_away'), 1)}"
    )
    btts = f"{forecast['p_btts']:.0%}" if forecast.get("p_btts") is not None else "—"
    over25 = f"{forecast['p_over25']:.0%}" if forecast.get("p_over25") is not None else "—"
    form_panel = (
        '<section class="pp-form-panel" aria-label="Recent form and match stats">'
        '<h3 class="pp-form-heading"><svg viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M4 19V11h4v8H4Zm6 0V5h4v14h-4Zm6 0v-6h4v6h-4Z"/></svg>Team form</h3>'
        '<div class="pp-form-teams">'
        f'{_form_team_markup(home["name"], context["form_home"])}'
        f'{_form_team_markup(away["name"], context["form_away"])}'
        '</div><div class="pp-form-stats">'
        '<div class="pp-form-stat"><svg viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M4 19V11h4v8H4Zm6 0V5h4v14h-4Zm6 0v-6h4v6h-4Z"/></svg>'
        f'<span class="pp-form-stat-copy"><span class="pp-form-stat-label">Avg Goals</span><strong class="pp-form-stat-value">{avg_goals}</strong></span></div>'
        '<div class="pp-form-stat"><svg viewBox="0 0 24 24" aria-hidden="true">'
        '<circle cx="12" cy="12" r="9"/><path d="m8 9 2-2 2 2-1 3-3-1-1-2Zm7-2 2 2-1 3-3-1 1-3 1-1Zm-5 8 3-1 2 2-2 2-3-1v-2Z"/></svg>'
        f'<span class="pp-form-stat-copy"><span class="pp-form-stat-label">BTTS</span><strong class="pp-form-stat-value">{btts}</strong></span></div>'
        '<div class="pp-form-stat"><svg viewBox="0 0 24 24" aria-hidden="true">'
        '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/>'
        '<path d="m12 12 7-7m-3 0h3v3"/></svg>'
        f'<span class="pp-form-stat-copy"><span class="pp-form-stat-label">Over 2.5</span><strong class="pp-form-stat-value">{over25}</strong></span></div>'
        '</div></section>'
    )
    st.markdown(form_panel, unsafe_allow_html=True)
    st.markdown('<h3 class="pp-h2h-title">Head-to-head</h3>', unsafe_allow_html=True)
    meetings = context["h2h"]
    if not meetings:
        st.caption("No previous meetings on record.")
        return
    meeting_rows = []
    for meeting in meetings:
        day = date.fromisoformat(meeting["date"]).strftime("%d %b %Y")
        meeting_rows.append(
            f'<div class="pp-h2h-row"><time datetime="{_safe(meeting["date"])}">{day}</time>'
            f'<span class="pp-h2h-teams">{_safe(meeting["home"])} v {_safe(meeting["away"])}</span>'
            f'<strong class="pp-h2h-score">{_safe(meeting["score"])}</strong></div>'
        )
    st.markdown(f'<div class="pp-h2h-list">{"".join(meeting_rows)}</div>', unsafe_allow_html=True)


def _render_match_detail(match: dict | None) -> None:
    with st.container(border=True, key="match-details-pane"):
        st.subheader("Match details")
        if match is None:
            st.caption("Select a fixture to see its match details here.")
            return
        details = load_match_details(match["id"])
        competition = details["competition"]
        home, away = details["home"], details["away"]
        kickoff = datetime.fromisoformat(details["kickoff_utc"].replace("Z", "+00:00"))
        stage = competition.get("stage")
        stage_label = f" · {stage}" if stage else ""
        st.markdown(
            f"**{_safe(competition['name'])}{_safe(stage_label)}**  \n"
            f"{kickoff:%a %d %b, %H:%M} UTC"
        )
        if details.get("neutral"):
            st.caption("Neutral venue")

        with st.container(key="match-detail-hero"):
            home_col, middle_col, away_col = st.columns([1, 0.45, 1], vertical_alignment="center")
            home_col.markdown(
                f'<div class="pp-detail-team">{_badge(home["name"], home.get("badge_url"), True)}'
                f'<span>{_safe(home["name"])}</span></div>',
                unsafe_allow_html=True,
            )
            result = details.get("result")
            middle_col.markdown(
                f'<div class="pp-score">{result["home_goals"]}–{result["away_goals"]}</div>'
                if result else '<div class="pp-muted" style="text-align:center">vs</div>',
                unsafe_allow_html=True,
            )
            away_col.markdown(
                f'<div class="pp-detail-team">{_badge(away["name"], away.get("badge_url"), True)}'
                f'<span>{_safe(away["name"])}</span></div>',
                unsafe_allow_html=True,
            )
            forecast = details.get("forecast")
            if forecast:
                _probability_bar(forecast)
                labels = {"H": home["name"], "D": "the draw", "A": away["name"]}
                runner_up = sorted(
                    (("H", forecast["p_home"]), ("D", forecast["p_draw"],), ("A", forecast["p_away"])),
                    key=lambda outcome: outcome[1],
                    reverse=True,
                )[1]
                st.markdown(
                    f'<p class="pp-detail-explanation">The model leans {_safe(labels[forecast["pick"]])}, '
                    f'{forecast["pick_prob"]:.0%} against {runner_up[1]:.0%} for '
                    f'{_safe(labels[runner_up[0]])} ({forecast["lead_points"]}-point lead).</p>',
                    unsafe_allow_html=True,
                )
            else:
                st.info(details.get("note") or "Forecast not available for this match.")

        if result and details.get("forecast"):
            pick_hit = details["forecast"]["pick"] == result["outcome"]
            st.caption(
                f"Forecast: {labels[details['forecast']['pick']]} · "
                f"Result: {result['home_goals']}–{result['away_goals']} · "
                f"{'Pick right' if pick_hit else 'Pick missed'}"
            )
        if details.get("flags"):
            for flag in details["flags"]:
                st.caption(f"{flag['type'].replace('_', ' ').title()} in {flag['days']} days")

        overview, goals_tab, correct_score_tab, corners_tab, form_tab = st.tabs(
            ["Overview", "Goals", "Correct score", "Corners", "Form & H2H"]
        )
        with overview:
            if not forecast:
                st.caption(details.get("note") or "Forecast not available for this match.")
            else:
                st.markdown("#### Forecast overview")
                goals = details["goals"]
                metric_cols = st.columns(2)
                metric_cols[0].metric(
                    "Expected goals",
                    f"{goals['exp_home']:.2f} – {goals['exp_away']:.2f}"
                    if goals["exp_home"] is not None and goals["exp_away"] is not None else "—",
                )
                metric_cols[1].metric("Expected total goals", f"{goals['exp_total']:.2f}" if goals["exp_total"] is not None else "—")
                metric_cols[0].metric("Over 1.5 goals", f"{forecast['over15']:.0%}" if forecast["over15"] is not None else "—")
                metric_cols[1].metric("Over 2.5 goals", f"{forecast['p_over25']:.0%}")
                metric_cols[0].metric("Both teams to score", f"{forecast['p_btts']:.0%}")
                _render_validation(details, "1x2")
        with goals_tab:
            goals = details["goals"]
            if not forecast or not goals["over"]:
                st.caption("Goal probabilities are not available for this match.")
            else:
                metric_cols = st.columns(3)
                metric_cols[0].metric(f"{home['name']} expected goals", f"{goals['exp_home']:.2f}" if goals["exp_home"] is not None else "—")
                metric_cols[1].metric("Expected total", f"{goals['exp_total']:.2f}" if goals["exp_total"] is not None else "—")
                metric_cols[2].metric(f"{away['name']} expected goals", f"{goals['exp_away']:.2f}" if goals["exp_away"] is not None else "—")
                st.markdown("**Over and under**")
                for line, probability in sorted(goals["over"].items(), key=lambda item: float(item[0])):
                    st.progress(probability, text=f"Over {line}: {probability:.0%} · Under: {1 - probability:.0%}")
                if goals.get("btts") is not None:
                    st.metric("Both teams to score", f"{goals['btts']:.0%}")
                _render_validation(details, "over25")
        with correct_score_tab:
            scores = details["correct_score"]
            if not scores["top"]:
                st.caption("Correct-score probabilities are not available for this match.")
            else:
                st.markdown("**Most likely scores**")
                for score in scores["top"][:5]:
                    st.progress(score["p"], text=f"{score['score']}: {score['p']:.1%}")
                if scores["grid"]:
                    st.markdown("**Score probability table**")
                    st.caption(scores["grid_note"])
                    st.dataframe(scores["grid"], hide_index=True, use_container_width=True)
                    if scores["grid_other"] is not None:
                        st.caption(f"Other scores: {scores['grid_other']:.1%}")
                _render_validation(details, "correct_score")
        with corners_tab:
            corners = details["corners"]
            if not corners["available"]:
                st.caption(corners.get("reason") or "Corner data is not available for this competition.")
            else:
                expected = corners.get("expected")
                if expected:
                    st.markdown("**Expected corners**")
                    expected_cols = st.columns(3)
                    expected_cols[0].metric(home["name"], f"{expected['home']:.1f}")
                    expected_cols[1].metric("Total", f"{expected['total']:.1f}")
                    expected_cols[2].metric(away["name"], f"{expected['away']:.1f}")
                if corners.get("total_over"):
                    st.markdown("**Total corners**")
                    for line, probability in sorted(corners["total_over"].items(), key=lambda item: float(item[0])):
                        st.progress(probability, text=f"Over {line}: {probability:.0%}")
                if corners.get("team_over"):
                    home_over, away_over = st.columns(2)
                    for side, label_col, team_name in (
                        ("home", home_over, home["name"]), ("away", away_over, away["name"]),
                    ):
                        label_col.markdown(f"**{_safe(team_name)}**")
                        for line, probability in sorted(corners["team_over"][side].items(), key=lambda item: float(item[0])):
                            label_col.progress(probability, text=f"Over {line}: {probability:.0%}")
                averages = corners.get("season_average")
                if averages:
                    st.markdown("**This season: all matches**")
                    for team_name, average in ((home["name"], averages.get("home_team")), (away["name"], averages.get("away_team"))):
                        if average:
                            st.write(
                                f"{team_name}: {average['matches']} matches · "
                                f"{_number(average['corners_for'], 1)} for · "
                                f"{_number(average['corners_against'], 1)} against · "
                                f"{_number(average['total_per_match'], 1)} total per match"
                            )
                _render_validation(details, "corners_total")
        with form_tab:
            _render_form_and_h2h(details, home, away)


def _render_matches() -> None:
    with st.container(key="matches-title"):
        st.title("Matches")
    selected_day = st.session_state.match_date.isoformat()
    data = load_dashboard(selected_day)
    day_fixtures = data["matches"]
    competitions = len({item["league"] for item in day_fixtures})
    display_day = st.session_state.match_date
    today = datetime.now(timezone.utc).date()
    st.markdown(
        '<section class="pp-mobile-summary">'
        f'<div><div class="pp-mobile-summary-label">{_safe(_day_label(display_day, today))}</div>'
        f'<div class="pp-mobile-summary-title">Matches</div>'
        f'<div class="pp-mobile-summary-date">{display_day:%A, %d %B %Y}</div></div>'
        f'<div class="pp-mobile-summary-stat"><strong>{len(day_fixtures)}</strong><span>Matches</span></div>'
        f'<div class="pp-mobile-summary-stat"><strong>{competitions}</strong><span>Competitions</span></div>'
        '</section>',
        unsafe_allow_html=True,
    )
    _render_date_strip()
    _render_league_filter(day_fixtures)
    with st.container(key="matches-gap"):
        pass
    visible = [
        item for item in day_fixtures
        if st.session_state.selected_league == "all" or item["league"] == st.session_state.selected_league
    ]
    counts: dict[str, int] = {}
    for fixture in visible:
        counts[fixture["league"]] = counts.get(fixture["league"], 0) + 1
    ordered_codes = [code for code in LEAGUES if counts.get(code)]
    selected = next((item for item in visible if item["id"] == st.session_state.selected_match_id), None)
    if selected is None and visible:
        selected = visible[0]
        st.session_state.selected_match_id = selected["id"]

    list_col, detail_col = st.columns([1.55, 0.9], gap="large")
    with list_col:
        with st.container(key="fixture-heading-row"):
            heading, count = st.columns([1, 0.4])
            heading.subheader("Fixtures")
            count.caption(f"{len(visible)} {'match' if len(visible) == 1 else 'matches'}")
        if not visible:
            st.markdown(
                '<div class="pp-empty"><strong>No matches on this day.</strong>'
                '<span>Try tomorrow to see the next fixtures.</span></div>',
                unsafe_allow_html=True,
            )
            st.button(
                "Show tomorrow’s matches",
                key="show-tomorrow",
                type="tertiary",
                on_click=_set_date,
                args=(st.session_state.match_date + timedelta(days=1),),
            )
        for code in ordered_codes:
            league_fixtures = [item for item in visible if item["league"] == code]
            with st.expander(
                f"{LEAGUES[code]['name']} · {len(league_fixtures)} "
                f"{'match' if len(league_fixtures) == 1 else 'matches'}",
                expanded=True,
            ):
                for fixture in league_fixtures:
                    _render_match_row(fixture)
    with detail_col:
        _render_match_detail(selected)


def _weekly_match_markup(pick: dict) -> str:
    kickoff = datetime.fromisoformat(pick["kickoff_utc"].replace("Z", "+00:00"))
    # Head-to-head stats are enrichment added by weekly_slate; render without
    # them rather than crashing the page if a pick arrives without the key.
    h2h = pick.get("h2h") or {
        "meetings": 0,
        "home_wins": 0,
        "draws": 0,
        "away_wins": 0,
    }
    if h2h["meetings"]:
        h2h_stats = (
            '<div class="pp-weekly-h2h-stats">'
            f'<div><span>{_safe(pick["home"])}</span><strong>{h2h["home_wins"]} wins</strong></div>'
            f'<div><span>Draws</span><strong>{h2h["draws"]}</strong></div>'
            f'<div><span>{_safe(pick["away"])}</span><strong>{h2h["away_wins"]} wins</strong></div>'
            '</div>'
        )
        h2h_label = f'Last {h2h["meetings"]} meetings'
    else:
        h2h_stats = '<p class="pp-muted">No previous meetings on record.</p>'
        h2h_label = "Head-to-head"

    return (
        '<details class="pp-weekly-match"><summary class="pp-weekly-row-summary">'
        f'<time class="pp-weekly-date-cell" datetime="{_safe(pick["kickoff_utc"])}">{kickoff:%a %d %b, %H:%M}</time>'
        '<span class="pp-weekly-match-teams">'
        f'<span class="pp-weekly-team">{_badge(pick["home"], pick.get("home_crest"))}<span>{_safe(pick["home"])}</span></span>'
        '<span class="pp-weekly-vs">vs</span>'
        f'<span class="pp-weekly-team pp-weekly-away">{_badge(pick["away"], pick.get("away_crest"))}<span>{_safe(pick["away"])}</span></span>'
        '</span>'
        f'<span class="pp-weekly-prediction">{_safe(pick["label"])}</span>'
        f'<strong class="pp-weekly-probability">{pick["p"]:.0%}</strong>'
        '<svg class="pp-weekly-chevron" viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="m6 9 6 6 6-6" fill="none" stroke="currentColor" stroke-width="2"/></svg>'
        '</summary><div class="pp-weekly-row-details">'
        f'<div><div class="pp-weekly-h2h-heading"><strong>Head-to-head</strong><span>{h2h_label}</span></div>{h2h_stats}</div>'
        f'<p class="pp-weekly-forecast-copy">Selected prediction: <strong>{_safe(pick["label"])} · {pick["p"]:.0%}</strong></p>'
        '</div></details>'
    )


def _render_weekly() -> None:
    with connect() as conn:
        weekly = weekly_slate_data(conn)
    picks = weekly["result_slate"]
    scores = weekly["correct_score_slate"]
    week_start = date.fromisoformat(weekly["week_start"])
    week_end = date.fromisoformat(weekly["week_end"])
    week_label = f"{week_start:%d %b} – {week_end:%d %b %Y}"
    expected = f"{picks['expected_correct']:.1f} of {picks['n']}" if picks["n"] else "—"
    all_chance = f"{picks['chance_all_correct']:.2%}" if picks["n"] else "—"

    st.markdown(
        '<header class="pp-weekly-header"><div>'
        '<h1 class="pp-weekly-title">Selected match forecasts</h1>'
        '<p class="pp-weekly-copy">Highest-probability 1X2 selections from the Premier League, '
        'La Liga, Serie A and Bundesliga.</p>'
        f'<p class="pp-weekly-date">{_safe(week_label)} · Times in UTC</p></div>'
        '<div class="pp-weekly-metrics">'
        '<div class="pp-weekly-metric"><span class="pp-weekly-metric-icon">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/>'
        '<path d="m8 12 2.5 2.5L16 9"/></svg></span>'
        f'<span class="pp-weekly-metric-label">Expected correct results</span><strong class="pp-weekly-metric-value">{expected}</strong></div>'
        '<div class="pp-weekly-metric"><span class="pp-weekly-metric-icon">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 19V5m0 14h16"/>'
        '<path d="M8 15v-4m4 4V7m4 8V3"/></svg></span>'
        f'<span class="pp-weekly-metric-label">Chance all selected results are correct</span><strong class="pp-weekly-metric-value">{all_chance}</strong></div>'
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

        league_codes = [code for code in LEAGUES if code in league_counts]
        options = ["all", *league_codes]
        if st.session_state.weekly_league_filter not in options:
            st.session_state.weekly_league_filter = "all"
        with st.container(key="weekly-filter-row"):
            filter_columns = st.columns([0.75] + [1.25 if code == "PL" else 1 for code in league_codes])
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
            key=lambda group: (
                -max(pick["p"] for pick in group[1]),
                league_names[group[0]],
            ),
        )
        st.markdown(
            '<div class="pp-weekly-table-head"><span>Date &amp; time (UTC)</span>'
            '<span>Match</span><span>Prediction</span><span>Probability</span><span></span></div>',
            unsafe_allow_html=True,
        )
        groups_markup = []
        for code, group_picks in sorted_groups:
            emblem = league_emblems[code]
            emblem_markup = f'<img src="{_safe(emblem)}" alt="">' if emblem else ""
            rows_markup = "".join(_weekly_match_markup(pick) for pick in group_picks)
            groups_markup.append(
                '<details class="pp-weekly-league" open><summary>'
                f'{emblem_markup}<strong class="pp-weekly-league-name">{_safe(league_names[code])}</strong>'
                f'<span class="pp-weekly-league-count">({len(group_picks)})</span>'
                '<svg class="pp-weekly-chevron" viewBox="0 0 24 24" aria-hidden="true">'
                '<path d="m6 9 6 6 6-6" fill="none" stroke="currentColor" stroke-width="2"/></svg>'
                f'</summary><div class="pp-weekly-rows">{rows_markup}</div></details>'
            )
        st.markdown("".join(groups_markup), unsafe_allow_html=True)
    else:
        st.info("No upcoming result forecasts are available this week.")

    st.subheader("Correct-score forecasts")
    st.caption("A correct score is a low-probability outcome; these are the most likely scorelines available.")
    if not scores["picks"]:
        st.info("Correct-score forecasts are not available for this week.")
    for pick in scores["picks"]:
        kickoff = datetime.fromisoformat(pick["kickoff_utc"].replace("Z", "+00:00"))
        with st.container(border=True):
            st.caption(
                f"{pick['league_name']} · "
                f"{kickoff:%a %d %b, %H:%M} UTC"
            )
            home_col, score_col, away_col = st.columns([1, 0.45, 1], vertical_alignment="center")
            home_col.markdown(
                f'<div class="pp-detail-team">{_badge(pick["home"], pick.get("home_crest"), True)}'
                f'<span>{_safe(pick["home"])}</span></div>',
                unsafe_allow_html=True,
            )
            score_col.markdown(
                f'<div class="pp-score">{_safe(pick["score"])}</div>',
                unsafe_allow_html=True,
            )
            away_col.markdown(
                f'<div class="pp-detail-team">{_badge(pick["away"], pick.get("away_crest"), True)}'
                f'<span>{_safe(pick["away"])}</span></div>',
                unsafe_allow_html=True,
            )
            st.caption(f"Most likely scoreline · {pick['p']:.1%}")
            if pick["alternatives"]:
                st.caption(
                    "Other likely scores: " + " · ".join(
                        f"{score} ({probability:.1%})"
                        for score, probability in pick["alternatives"]
                    )
                )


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
        label = f"{date.fromisoformat(day):%b} {date.fromisoformat(day).day}"
        x_ticks.append(
            f'<text class="pp-results-axis-label" x="{x:.1f}" y="{bottom + 25}" text-anchor="middle">{_safe(label)}</text>'
        )
    markers = "".join(
        f'<circle class="pp-results-point" cx="{x:.1f}" cy="{y:.1f}" r="4"/>'
        for x, y, _, _ in coords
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
        "Results window",
        (7, 30, 90),
        index=1,
        format_func=lambda value: f"Last {value} Days",
        label_visibility="collapsed",
        key="results-period",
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
    kpis = (
        '<section class="pp-results-kpis" aria-label="Results summary">'
        f'<article class="pp-results-kpi"><svg class="pp-results-trophy" viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M7 3h10v3h4v3a5 5 0 0 1-5 5h-.3A5 5 0 0 1 13 16v2h4v3H7v-3h4v-2a5 5 0 0 1-2.7-2H8a5 5 0 0 1-5-5V6h4V3Zm0 5H5v1a3 3 0 0 0 2.2 2.9A8 8 0 0 1 7 9V8Zm10 0v1a8 8 0 0 1-.2 2.9A3 3 0 0 0 19 9V8h-2Z"/></svg>'
        f'<div><strong>{accuracy_text}</strong><span>Accuracy</span><small class="{change_class}">{change_text}</small></div></article>'
        '<article class="pp-results-kpi"><svg class="pp-results-hit" viewBox="0 0 24 24" aria-hidden="true">'
        '<circle cx="12" cy="12" r="10"/><path d="m7 12 3.2 3.2L17.5 8"/></svg>'
        f'<div><strong>{current_hits}</strong><span>Correct Picks</span></div></article>'
        '<article class="pp-results-kpi"><svg class="pp-results-miss" viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="m6 6 12 12M18 6 6 18"/></svg>'
        f'<div><strong>{current_n - current_hits}</strong><span>Wrong Picks</span></div></article>'
        '<article class="pp-results-kpi"><svg class="pp-results-trend-icon" viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M3 19V5m0 14h18M6 15l4-5 4 3 5-7m-4 0h4v4"/></svg>'
        f'<div><strong>{current_n}</strong><span>Total Matches</span></div></article></section>'
    )
    st.markdown(kpis, unsafe_allow_html=True)

    trend_col, breakdown_col = st.columns([1.85, 1], gap="medium")
    with trend_col:
        trend_points = [{"date": item["date"], "n": item["n"], "hits": item["hits"]} for item in current_days]
        st.markdown(
            '<section class="pp-results-panel"><div class="pp-results-chart-heading"><h3>Performance Trend</h3>'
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
            f'<section class="pp-results-panel"><h3>Prediction Breakdown</h3>{breakdown_content}</section>',
            unsafe_allow_html=True,
        )

    st.markdown('<div class="pp-results-match-title"><h3>Match results</h3></div>', unsafe_allow_html=True)
    day_options = [item["date"] for item in days]
    default_day = st.session_state.results_date if st.session_state.results_date in day_options else day_options[0]
    result_day = st.selectbox(
        "Choose a results day",
        day_options,
        index=day_options.index(default_day),
        format_func=lambda value: f"{date.fromisoformat(value):%d %b} · "
        f"{next(item['n'] for item in days if item['date'] == value)} matches",
    )
    st.session_state.results_date = result_day
    results = load_results(result_day)
    if results["summary"]["n"] == 0:
        st.info("No graded matches for this day. Choose another day to review results.")
        return
    for league in results["leagues"]:
        with st.expander(f"{league['name']} · {len(league['matches'])} matches", expanded=True):
            for match in league["matches"]:
                with st.container(border=True):
                    left, score, outcome = st.columns([2, 0.55, 1])
                    with left:
                        st.write(f"{match['home']}  vs  {match['away']}")
                        _probability_bar(match["forecast"])
                    score.markdown(
                        f'<div class="pp-score">{match["result"]["home_goals"]}–{match["result"]["away_goals"]}</div>',
                        unsafe_allow_html=True,
                    )
                    outcome.markdown(
                        '<span class="pp-pick-right">Pick right</span>' if match["pick_hit"]
                        else '<span class="pp-pick-missed">Pick missed</span>',
                        unsafe_allow_html=True,
                    )


def _render_insights() -> None:
    st.title("Insights")
    old, live = st.columns(2)
    old.button(
        "Old matches",
        key="insights-backtest",
        type="primary" if st.session_state.insights_source == "backtest" else "secondary",
        on_click=lambda: setattr(st.session_state, "insights_source", "backtest"),
        use_container_width=True,
    )
    live.button(
        "Live forecasts",
        key="insights-live",
        type="primary" if st.session_state.insights_source == "live" else "secondary",
        on_click=lambda: setattr(st.session_state, "insights_source", "live"),
        use_container_width=True,
    )
    data = load_insights(st.session_state.insights_source)
    if not data["available"]:
        st.info(data.get("note") or "Backtest results are not available.")
        return
    if data["n"] == 0:
        st.info("No graded live forecasts yet. Insights appear after forecast results are recorded.")
        return
    st.caption(
        f"{data['n']} graded live {'forecast' if data['n'] == 1 else 'forecasts'}. "
        "These summaries describe recorded predictions, not future outcomes."
    )
    if data["n"] < 100:
        st.warning("Early sample: fewer than 100 graded matches. Treat these patterns as provisional.")
    if data["confidence"]:
        st.subheader("Pick accuracy by confidence")
        confidence = data["confidence"]
        chart = {
            f"{band['from']:.0%}–{band['to']:.0%}": {
                "Observed pick accuracy": band["hit_rate"],
                "Average confidence": band["confidence"],
            }
            for band in confidence
        }
        st.bar_chart(chart)
        st.dataframe(
            [{
                "Confidence band": f"{band['from']:.0%}–{band['to']:.0%}",
                "Matches": band["n"],
                "Pick accuracy": f"{band['hit_rate']:.0%}",
                "Average confidence": f"{band['confidence']:.0%}",
            } for band in confidence],
            hide_index=True,
            use_container_width=True,
        )
    if data["thresholds"]:
        st.subheader("Does a bigger lead mean a safer pick?")
        st.caption("Lead is the top probability minus the next-highest probability.")
        st.dataframe(
            [{
                "Probability lead": f"{band['from']:.0%}–{band['to']:.0%}",
                "Matches": band["n"],
                "Pick accuracy": f"{band['hit_rate']:.0%}",
            } for band in data["thresholds"]],
            hide_index=True,
            use_container_width=True,
        )
    if data["comparison"]:
        st.subheader("Model comparison")
        st.dataframe(
            [{
                "Forecast source": item["model"],
                "Matches": item["n"],
                "Log loss": f"{item['logloss']:.3f}",
                "Top picks right": "—" if item["pick_rate"] is None else f"{item['pick_rate']:.0%}",
            } for item in data["comparison"]],
            hide_index=True,
            use_container_width=True,
        )
    if data["leagues"]:
        st.subheader("Goals per match by league")
        st.dataframe(
            [{
                "League": league["league_name"],
                "Matches": league["n"],
                "Goals per match": f"{league['goals_per_match']:.2f}",
            } for league in data["leagues"]],
            hide_index=True,
            use_container_width=True,
        )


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
