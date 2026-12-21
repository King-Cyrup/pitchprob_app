import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from markets_menu import event_probabilities, top_scores
from slate import build_slate, correct_score_picks
from weekly_slate import _head_to_head_record


def test_scoreline_market_probabilities_and_scores():
    grid = np.array([[0.1, 0.2], [0.3, 0.4]])
    probabilities = event_probabilities(grid)

    assert probabilities == {"H": 0.3, "D": 0.5, "A": 0.2}
    assert sum(probabilities.values()) == pytest.approx(1.0)
    assert top_scores(grid, 2) == [("1-1", 0.4), ("1-0", 0.3)]


def test_weekly_picks_are_ranked_capped_and_report_honest_probabilities():
    candidates = [
        {
            "id": match_id,
            "league": "PL" if match_id < 15 else "UNL",
            "home": f"Home {match_id}",
            "away": f"Away {match_id}",
            "kickoff_utc": f"2026-12-{match_id + 1:02d}T12:00:00Z",
            "probs": {"H": 0.6, "D": 0.2, "A": 0.2},
        }
        for match_id in range(20)
    ]

    slate = build_slate(candidates)

    assert slate["n"] == 13
    assert [pick["p"] for pick in slate["picks"]] == sorted(
        [pick["p"] for pick in slate["picks"]], reverse=True
    )
    assert slate["expected_correct"] == pytest.approx(13 * 0.6)
    assert slate["chance_all_correct"] == pytest.approx(math.pow(0.6, 13))
    assert all(pick["league"] == "PL" for pick in slate["picks"])
    assert build_slate(candidates[:2])["n"] == 2


def test_correct_score_picks_keep_team_names_and_alternatives():
    candidates = [
        {
            "id": 1,
            "league": "PL",
            "home": "Home FC",
            "away": "Away FC",
            "kickoff_utc": "2026-12-05T12:00:00Z",
            "top_scores": [("1-1", 0.14), ("1-0", 0.12), ("2-1", 0.1)],
        }
    ]

    result = correct_score_picks(candidates)

    assert result["picks"][0]["home"] == "Home FC"
    assert result["picks"][0]["away"] == "Away FC"
    assert result["picks"][0]["score"] == "1-1"
    assert result["picks"][0]["alternatives"] == [("1-0", 0.12), ("2-1", 0.1)]


def test_head_to_head_record_uses_last_five_meetings_and_current_team_order():
    pick = {
        "home": "Home FC",
        "away": "Away FC",
        "kickoff_utc": "2026-12-01T12:00:00Z",
    }
    meetings = [
        {"match_date": "2026-11-25", "home": "Home FC", "away": "Away FC", "home_goals": 2, "away_goals": 0},
        {"match_date": "2026-11-20", "home": "Away FC", "away": "Home FC", "home_goals": 1, "away_goals": 0},
        {"match_date": "2026-11-10", "home": "Home FC", "away": "Away FC", "home_goals": 1, "away_goals": 1},
        {"match_date": "2026-11-05", "home": "Home FC", "away": "Away FC", "home_goals": 2, "away_goals": 1},
        {"match_date": "2026-11-01", "home": "Away FC", "away": "Home FC", "home_goals": 0, "away_goals": 2},
        {"match_date": "2026-10-20", "home": "Home FC", "away": "Away FC", "home_goals": 0, "away_goals": 1},
        {"match_date": "2026-12-02", "home": "Home FC", "away": "Away FC", "home_goals": 5, "away_goals": 0},
    ]

    assert _head_to_head_record(pick, meetings) == {
        "meetings": 5,
        "home_wins": 3,
        "draws": 1,
        "away_wins": 1,
    }
