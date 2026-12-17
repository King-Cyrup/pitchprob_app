"""Elo ratings and the blend with the goals model (tested: +0.005 log loss on 3,458 real club matches)."""
import math
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

K, HOME_ADV, START = 20.0, 60.0, 1500.0     # settings used in the test; change only with a new test


class EloRatings:
    def __init__(self, k=K, home_adv=HOME_ADV, start=START):
        self.k, self.home_adv, self.start, self.r = k, home_adv, start, {}

    def diff(self, league: str, home: str, away: str) -> float:
        """Home rating plus home advantage minus away rating, BEFORE the match is played."""
        return self.r.get((league, home), self.start) + self.home_adv - self.r.get((league, away), self.start)

    def update(self, league: str, home: str, away: str, hg: int, ag: int) -> None:
        self.update_batch([(league, home, away, hg, ag)])

    def update_batch(self, matches) -> None:
        """Apply one date's results using ratings fixed at the start of that date."""
        changes = {}
        for league, home, away, hg, ag in matches:
            home_key, away_key = (league, home), (league, away)
            a = self.r.get(home_key, self.start)
            b = self.r.get(away_key, self.start)
            expected = 1 / (1 + 10 ** (-(a + self.home_adv - b) / 400))
            score = 1.0 if hg > ag else 0.0 if hg < ag else 0.5
            margin = math.log(abs(hg - ag) + 1) + 1 if hg != ag else 1.0
            delta = self.k * margin * (score - expected)
            changes[home_key] = changes.get(home_key, 0.0) + delta
            changes[away_key] = changes.get(away_key, 0.0) - delta

        for team, change in changes.items():
            self.r[team] = self.r.get(team, self.start) + change


def _date_groups(matches: pd.DataFrame):
    date_column = next((name for name in ("match_date", "date") if name in matches), None)
    if date_column is None:
        return (np.array([position]) for position in range(len(matches)))
    return matches.groupby(date_column, sort=True, dropna=False).indices.values()


def _match_values(rows: pd.DataFrame):
    return [
        (row.league, row.home, row.away, row.hg, row.ag)
        for row in rows.itertuples(index=False)
    ]


def fit_ratings(matches: pd.DataFrame) -> EloRatings:
    """Build final ratings from historical matches without order effects within a date."""
    elo = EloRatings()
    for positions in _date_groups(matches):
        elo.update_batch(_match_values(matches.iloc[positions]))
    return elo


def pre_match_diffs(matches: pd.DataFrame) -> pd.Series:
    """Return pre-match-date Elo differences, independent of input and same-day row order."""
    elo = EloRatings()
    diffs = np.empty(len(matches), dtype=float)
    for positions in _date_groups(matches):
        rows = matches.iloc[positions]
        for position, row in zip(positions, rows.itertuples(index=False)):
            diffs[position] = elo.diff(row.league, row.home, row.away)
        elo.update_batch(_match_values(rows))
    return pd.Series(diffs, index=matches.index)


class EloMapper:
    """Turns an Elo difference into probabilities [home, draw, away]. Refit on earlier matches before every use."""
    def fit(self, diffs, results):                       # results: 0 = home win, 1 = draw, 2 = away win
        self.model = make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=2000))
        self.model.fit(np.asarray(diffs, dtype=float).reshape(-1, 1), np.asarray(results))
        return self

    def predict(self, diffs) -> np.ndarray:
        return self.model.predict_proba(np.asarray(diffs, dtype=float).reshape(-1, 1))


def blend(goals_model_probs, elo_probs, weight: float = 0.5) -> np.ndarray:
    """Weighted average of two probability tables (rows = matches, columns = H, D, A). 0.5 was the best tested weight."""
    out = (1 - weight) * np.asarray(goals_model_probs) + weight * np.asarray(elo_probs)
    return out / out.sum(axis=1, keepdims=True)
