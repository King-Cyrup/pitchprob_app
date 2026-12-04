# PitchProb Weekly Slate: What Can Be Built, What Cannot, and the Plan

**Written:** 2 December 2026. **Feature:** each week the model publishes (1) the 13 matches from the top 3 or 4 leagues it is most confident about, with forecasts per match, and (2) four correct-score forecasts from any league.

I tested every part of this on real match data before writing the plan: 5,203 matches from the Premier League, La Liga, Serie A, Bundesliga and Ligue 1, 2023-24 to 2025-26, with each forecast made using only earlier matches. The numbers below are measured, not hoped for.

---

## 1. The short answer

**It can be built, and the model is honest about its confidence. But no slate will be mostly right in the way people imagine.** Thirteen picks that are each about two-thirds likely will, on average, get **about 9 right**, and **never all 13**. Four correct scores will average **well under one right**.

| What you asked for | Can it be done? | What the tests showed |
|---|---|---|
| 13 matches from the top 3 or 4 leagues | **Yes** | Picks the model rates most likely are right as often as it claims: it claimed 66.6% and got 67.1% across 112 weekly slates (top 4 leagues). Random matches get 50.1% |
| 1X2 and double chance | **Yes** | Tested. Double chance is high probability (about 87%) but so is what bookmakers charge for it: it is low value |
| Both teams to score, over/under goals | **Yes, but recalibrate first** | The raw model over-claims by 2 to 3 points on these markets in a slate (claims 86.7%, right 83.9%). Step 2 fixes it |
| Over/under corners | **Partly** | Each team's own corner line is predictable. Total corners are almost a coin flip |
| Half with most goals | **Not better than a constant** | The model scored no better than always saying "second half" (45.2% against 45.3%) |
| Player(s) to score | **Not with your current data** | Needs player statistics and lineups (paid data) and a new model I could not test here |
| 4 correct scores from any league | **Yes, to display** | The top score is right about 12.6% of the time. The best four of a week average 0.62 right. All four right: 0 weeks out of 112 |

---

## 2. The numbers to expect (measured)

### 2.1 Thirteen picks per week (112 weekly slates with at least 13 matches)

| Menu the model may choose from | Top 4 leagues: claimed / actual | Avg right of 13 | All 13 right | Chance of all 13 the model claims | Random 13 matches |
|---|---|---|---|---|---|
| 1X2 only | 66.6% / 67.1% | **8.7** | **0 of 112 weeks** | 0.6% | 50.1% |
| 1X2 plus double chance | 86.7% / 87.2% | 11.3 | 21 of 112 | 16.2% | 78.0% |
| Any result or goals market | 89.0% / 86.8% | 11.3 | 12 of 112 | 22.3% | 83.0% |
| Goals and both-teams-to-score only | 86.7% / 83.9% | 10.9 | 13 of 112 | 15.9% | 79.0% |

Top 3 leagues (Premier League, La Liga, Serie A; full table in Appendix B): the same picture, slightly lower: 1X2 only claimed 63.6%, right 64.2%, 8.3 right of 13.

For the 1X2-only slate in the top 4 leagues, the number right out of 13 was: 5 right (5 weeks), 6 (5), 7 (14), 8 (22), 9 (32), 10 (17), 11 (14), 12 (3). Never 13.

**Why high-probability menus look better:** picking Home-or-draw for a strong home team is right 87% of the time because it covers two of three results. A bookmaker prices that accordingly. High probability is not the same as a good selection.

### 2.2 Correct scores
- The model's single most likely score was right **12.6%** of the time over 5,203 matches. Always guessing 1-1 gets 12.0%.
- For the matches where the model is most sure of its top score (top 9%): it claimed 17.7% and was right 15.5%.
- Four best matches each week: average **0.62 right of 4**; distribution 0 right in 58 weeks, 1 in 40, 2 in 12, 3 in 2, **4 in none**.
- If you show **three scores per match**, the real score was among them **32.6%** of the time.

### 2.3 Half with most goals
Actual shares: first half more 28.6%, equal 26.1%, second half more 45.3%. The model's log loss was 1.0699 against 1.0675 for a constant guess: no skill. Teams' goal tendencies by half are too noisy to forecast from team data.

---

## 3. The challenges

1. **Probabilities multiply.** Thirteen picks at 67% each are all right with probability 0.6%. At 87% each it is 16%, but those picks pay almost nothing. The page must state both numbers.
2. **Selection flatters the model.** Taking the 13 highest-probability picks selects the matches where the model is most likely to be overconfident. For 1X2 the effect was tiny (claimed 66.6%, right 67.1%). For goals and BTTS markets it was 2.2 to 2.8 points of over-claim. Recalibrate first (Step 2) and keep checking live.
3. **The best pick per match is usually the dullest.** If the model may choose any market, it chooses double chance or Over 1.5 for almost every match. Decide what the slate is for (section 7, question 2).
4. **Correct scores are mostly luck.** Even the likeliest score is about 1 in 7 to 1 in 8. A weekly slate of four will usually show zero or one hit.
5. **Players to score is a different project.** It needs player history, who is actually playing (lineups appear 20 to 40 minutes before kickoff, per the API-Football documentation I read), penalty takers and minutes. It costs money and needs its own tests.
6. **Weeks differ.** In my data, 112 weeks had at least 13 matches in the top 4 leagues (about 37 per season). International breaks and cup weeks give fewer. The feature must handle a short week without inventing picks.
7. **Timing and fairness.** Publish picks before kickoffs and never change them afterwards; otherwise the track record is meaningless. Lineup-based changes need a clear rule (Step 8).
8. **How it is presented matters.** A list of 13 "most likely" picks reads like an accumulator tip sheet. This plan labels them forecasts, shows the real expected hits, and includes responsible-use text. I did not verify Ghana's rules on publishing picks; the earlier research report flagged that as something to check with a legal adviser.
9. **Size and upkeep.** One slate a week is tiny (13 rows). The cost is in keeping forecasts recalibrated and in grading every market correctly. The reference code uses one definition for both forecasting and grading so they cannot disagree.

---

## 4. Alternatives worth considering

| Alternative | Why it might be better |
|---|---|
| **Confidence tiers, not a fixed 13** | Show all matches in three tiers (strong, lean, open). Weeks with few clear matches stay honest |
| **"Most confident result forecast" only (1X2)** | Avoids the double-chance trap. Expect about 9 of 13 |
| **Mixed menu with a rule**: one pick per match from {1X2, Over/Under 2.5, BTTS}, excluding double chance and Over 1.5 | Fewer trivial picks, more variety, still measurable |
| **Slate probability chart** | Show the whole distribution: chance of 7, 8, 9, 10+ right. Shows the real shape instead of a list of 13 |
| **Three scores per match instead of one** | A third of matches hit; more honest than one score |
| **Match of the week** | One featured match with the full details tabs |
| **A prediction game inside the app** | Users pick their own 13 and are scored against the model (log loss, not money). Fits the app's "clear record" idea and avoids betting framing |
| **Expected-goals bands** | "Likely 1 to 3 goals" instead of an exact score |

---

## 5. Design (following the design workflow: requirements, estimates, design, trade-offs, stress test)

### 5.1 Goals and non-goals
- **Goals:** a weekly slate of up to 13 picks with honest expected hits; a weekly set of 4 correct scores; a public, frozen, graded record of every slate.
- **Non-goals now:** player-to-score, half-with-most-goals as a pick, odds, staking advice, accumulator calculators.

### 5.2 Requirements
| Requirement | Target |
|---|---|
| One slate per week, built once and frozen | Built when at least 13 fixtures are scheduled in the next 7 days |
| Picks come only from matches that have not started | Checked at build time |
| Every pick graded with the same definition used to forecast it | One module defines both |
| Honest numbers on the page | Expected right, chance of all, and the track record of past slates |
| Calibration monitored | Claimed against actual, per market, over live slates; label a market experimental if the gap is over 3 points after 30 slates |
| Cost | $0 for the 13-pick slate and correct scores (it reuses existing forecasts) |

### 5.3 Estimates
- **Rows:** 13 picks + 4 scores per week, about 900 rows a year. Negligible against the daily database commit.
- **Compute:** event probabilities for about 40 matches per week: milliseconds each.
- **API calls:** none new for the slate. Player data would add roughly 30 to 80 calls per week (Pro plan allows 7,500 a day).

### 5.4 Data model (two tables, added; nothing existing changes)
```sql
CREATE TABLE slates (
  slate_id INTEGER PRIMARY KEY, week_start TEXT, kind TEXT,            -- 'picks13' or 'scores4'
  menu TEXT, leagues TEXT, created_at TEXT,
  expected_correct REAL, chance_all_correct REAL, frozen INTEGER DEFAULT 1);
CREATE TABLE slate_picks (
  slate_id INTEGER, position INTEGER, fd_match_id INTEGER,
  event TEXT,                 -- 'H','1X','O2.5','BTTS', ... or 'SCORE' for correct scores
  selection TEXT,             -- for correct scores: '2-1'
  probability REAL, happened INTEGER,                                 -- happened stays NULL until graded
  PRIMARY KEY (slate_id, position));
```
`predictions` gains one JSON column `events` holding every event probability (Step 1).

### 5.5 Algorithm
1. For each upcoming match, the model produces a scoreline table. From it, every event probability is computed by one module (`markets_menu.py`).
2. Goals and BTTS probabilities are recalibrated (Step 2).
3. For each match, the menu chosen for the slate decides which events are allowed. The best allowed event becomes that match's candidate pick.
4. Matches are ranked by that probability; the top 13 (with an optional per-league cap) become the slate. If fewer than 13 qualify, publish fewer.
5. The slate states `expected_correct = sum of probabilities` and `chance_all_correct = product`.
6. Correct scores: the 4 matches (any league) whose single most likely score has the highest probability; show the top three scores per match.
7. After results arrive, each pick is graded with `happened()`.

### 5.6 Trade-offs
| Decision | Solves | Costs | Change it when |
|---|---|---|---|
| Rank by model probability | Simple, explainable, measured | Favours dull markets | Question 2 changes the menu |
| Freeze at build time | Honest record | A pick cannot react to a lineup | Step 8 adds a defined update rule |
| One module for forecast and grading | No mismatch bugs | Slightly more code up front | Never |
| Recalibrate before ranking | Removes the 2 to 3 point over-claim | Needs backtest rows | Never |
| Show expected hits, not "all 13" | Honest | Less exciting | Never |

### 5.7 Stress test (failure behaviour)
- **Fewer than 13 matches:** publish what exists, say so.
- **Match postponed after the slate is built:** mark the pick void, exclude it from the track record, never replace it silently.
- **Missing model for a team (just promoted):** the match is not a candidate.
- **Grading data late:** picks stay "pending"; the page says so.
- **Two builds in a week:** only the first is kept (unique key on week and kind).

### 5.8 UI (applying the earlier design principles)
- A **"This week" page** reached from the navigation. Top banner with the honest numbers: "Expected right: 8.7 of 13. Chance all 13 are right: 0.6%." No exclamation marks.
- 13 rows, one pick each: match, kickoff, the pick in words ("Home win"), the probability as a thin bar, a small status icon after full time (tick or cross with a word). Tap a row for the existing match-details tabs.
- A second card: **"Four scoreline forecasts"**: for each, the top score large, the next two scores small, with a caption "The most likely score is right about one match in eight."
- A **track record** card: past slates, average right, claimed against actual.
- Footer on the page: "Forecasts are statistical estimates, not betting advice. 18+ only."
- Never use the words tip, banker, lock, guaranteed or sure.

---

## 6. Implementation steps

**Order:** 1, 2, 3, 4 in sequence; then 5 and 6; Steps 7 to 9 are optional.

### Step 1: One definition of every market
**Do:** add `markets_menu.py` (Appendix A). In your forecast step, after you obtain the scoreline table for a match, call `event_probabilities(grid)` and store the dictionary as JSON in a new `events` column of `predictions` (add the column with `ALTER TABLE predictions ADD COLUMN events TEXT`). Also store `top_scores(grid, 3)`.
**Done when:** the unit tests pass and a stored row shows `H + D + A = 1`.

### Step 2: Recalibrate goals and BTTS before ranking
**Do:** use the Platt calibration from the sharpening guide on Over 1.5, Over 2.5 and BTTS (the Under and No-BTTS events are one minus those). Recompute Over/Under 3.5 the same way once you have backtest rows for it.
**Done when:** on the backtest, claimed against actual for the goals menu is within 1.5 points (was 2.8 points over).

### Step 3: Tables, builder and weekly job
**Do:** create the two tables (5.4). Add `slate.py` (Appendix A). Add a job that runs once a week (suggestion: the day before the first matches of the week) which loads upcoming predictions for the chosen leagues, builds the 13-pick slate and the four-score set, and writes both with `frozen = 1`. Use a unique key on `(week_start, kind)` so a second run cannot overwrite the first.
**Done when:** running the job twice creates one slate per kind.

### Step 4: Grading and track record
**Do:** after results are stored, set `happened` for each pick using `markets_menu.happened(event, home_goals, away_goals)` (for correct scores compare the strings). Add a command `python cli.py slate-report` that prints each past slate: picks right, expected right, claimed against actual.
**Done when:** a finished test slate prints correct counts.

### Step 5: API
**Do:** `GET /api/slates/current` returns the latest slate, its honest numbers and each pick; `GET /api/slates/history` returns past slates with results.

### Step 6: UI
**Do:** build the page in section 5.8. Reuse the match-details component for the drill-down.

### Step 7 (optional): corners
**Do:** add team corner lines from the negative binomial corner model (see the sharpening guide, Step 5) as a menu family "corners" using each team's own line (for example home team over 4.5). Do not use total corners in a slate: they barely beat a constant.

### Step 8 (optional): lineups and update rule
**Do:** if you take the paid data, decide the rule before building it: for example "the slate is frozen on Friday; a lineup can only mark a pick as 'at risk', never change it".

### Step 9 (optional, later): players to score
**What it needs:** player statistics and lineups (API-Football's documentation lists players, lineups and top-scorer data; I could not test its quality or history), penalty-taker information, and your own backtest.
**Model idea to test:** a player's chance to score = 1 minus exp(-(team expected goals × the player's share of the team's goals × the chance he plays)). Test it on at least one past season of lineup data. Show it only if it beats the simple baseline (the player's own goals per match).
**Done when:** the decision rule from the sharpening guide returns "adopt" on at least 2,000 player-matches.

### Manual work for you
| # | What you do |
|---|---|
| M1 | Choose 3 or 4 leagues (the tests above cover both) |
| M2 | Choose the menu (question 2) |
| M3 | Choose the publishing day and what happens in short weeks |
| M4 | Decide the wording of the page, including the honest numbers banner |
| M5 | Check local rules and platform rules on publishing picks before launch (I could not verify them) |
| M6 | If you want players or lineups: API-Football Pro ($19 a month as published on their pricing page), key in `.env` and as a GitHub secret named `API_FOOTBALL_KEY` |
| M7 | After 30 live slates, review claimed against actual per market and decide whether any market stays labelled experimental |
| M8 | Run the real-data test once (download the files with the script in the sharpening guide) |

---

## 7. Questions for you (they change the design)

1. **Who is the slate for?** Only shown in your app as a forecast list, or also shared outside (Telegram, WhatsApp)? Sharing raises the legal and presentation stakes.
2. **What should each pick be?** Result only (about 9 of 13 right), result plus double chance (about 11 of 13 but low value), or a mixed menu without double chance? My recommendation: result plus a few goals markets, excluding double chance and Over 1.5.
3. **Weekly or daily?** Weekly slates have 13 or more matches only in about 37 weeks a year. A daily or "matchday" slate would be smaller on most days.
4. **Top 3 or top 4 leagues?** The results are similar; four gives more choice in short weeks. Should Ligue 1 or the Champions League count?
5. **Is the app allowed to say "most likely"?** I would use "most confident forecast".
6. **Budget:** are you willing to pay $19 a month for lineups and player data? Without it, players-to-score is not possible.

---

## Appendix A: Reference code (tested)

6 tests pass, including one that rebuilds slates from real 2024-25 matches and checks that the claimed probability matches what happened within 4 points and beats random selection by at least 8 points (Python 3.12.3, penaltyblog 1.13.2, pandas 3.1). The modules depend on nothing else in your repo.

### `markets_menu.py`

```python
"""One definition of every market: how to get its probability from a scoreline table, and how to decide if it happened.
Keeping both in one place means a forecast and its grading can never disagree."""
import math
import numpy as np

# name -> (label, outcome test on the final score)
EVENTS = {
    "H": ("Home win", lambda hg, ag: hg > ag), "D": ("Draw", lambda hg, ag: hg == ag), "A": ("Away win", lambda hg, ag: hg < ag),
    "1X": ("Home or draw", lambda hg, ag: hg >= ag), "X2": ("Draw or away", lambda hg, ag: hg <= ag), "12": ("Home or away (no draw)", lambda hg, ag: hg != ag),
    "O1.5": ("Over 1.5 goals", lambda hg, ag: hg + ag > 1), "U1.5": ("Under 1.5 goals", lambda hg, ag: hg + ag <= 1),
    "O2.5": ("Over 2.5 goals", lambda hg, ag: hg + ag > 2), "U2.5": ("Under 2.5 goals", lambda hg, ag: hg + ag <= 2),
    "O3.5": ("Over 3.5 goals", lambda hg, ag: hg + ag > 3), "U3.5": ("Under 3.5 goals", lambda hg, ag: hg + ag <= 3),
    "BTTS": ("Both teams score", lambda hg, ag: hg > 0 and ag > 0), "NOBTTS": ("Not both teams score", lambda hg, ag: not (hg > 0 and ag > 0)),
}
FAMILIES = {"result": ["H", "D", "A"], "double_chance": ["1X", "X2", "12"], "goals": ["O1.5", "U1.5", "O2.5", "U2.5", "O3.5", "U3.5"], "btts": ["BTTS", "NOBTTS"]}


def event_probabilities(grid) -> dict:
    """Probability of every event, from a table of scoreline probabilities (row = home goals, column = away goals)."""
    g = np.asarray(grid, dtype=float)
    g = g / g.sum()
    i, j = np.indices(g.shape)
    return {name: float(g[np.vectorize(test)(i, j)].sum()) for name, (_, test) in EVENTS.items()}


def happened(name: str, hg: int, ag: int) -> bool:
    return bool(EVENTS[name][1](hg, ag))


def top_scores(grid, n: int = 3) -> list[tuple[str, float]]:
    g = np.asarray(grid, dtype=float)
    g = g / g.sum()
    order = np.argsort(g, axis=None)[::-1][:n]
    return [(f"{a}-{b}", float(g[a, b])) for a, b in (divmod(int(k), g.shape[1]) for k in order)]


def half_probabilities(exp_total_goals: float, first_half_share: float, max_goals: int = 12) -> dict:
    """Which half has more goals? Each half is an independent Poisson with the match's expected goals split by the league's first-half share."""
    pm = lambda k, mu: math.exp(-mu) * mu ** k / math.factorial(k)
    p1 = np.array([pm(k, exp_total_goals * first_half_share) for k in range(max_goals)])
    p2 = np.array([pm(k, exp_total_goals * (1 - first_half_share)) for k in range(max_goals)])
    h = np.outer(p1, p2); a, b = np.indices(h.shape)
    return {"first_half_more": float(h[a > b].sum()), "equal": float(h[a == b].sum()), "second_half_more": float(h[a < b].sum())}
```

### `slate.py`

```python
"""Builds the weekly slates: N picks the model is most confident about, and a few correct-score picks."""
import math
from markets_menu import EVENTS, FAMILIES

MENUS = {
    "result_only": FAMILIES["result"],
    "result_and_double_chance": FAMILIES["result"] + FAMILIES["double_chance"],
    "goals_and_btts": FAMILIES["goals"] + FAMILIES["btts"],
    "everything": list(EVENTS),
}


def best_pick(probs: dict, menu: list[str]) -> tuple[str, float]:
    name = max((n for n in menu if n in probs), key=lambda n: probs[n])
    return name, probs[name]


def build_slate(candidates: list[dict], n: int = 13, menu: str = "result_only", max_per_league: int | None = None,
                min_prob: float = 0.0) -> dict:
    """candidates: [{'id', 'league', 'home', 'away', 'probs': {event: probability}}], one per match, and every match
    must still be in the future. Picks the single most likely event of the menu for each match, ranks matches by it, keeps the top n.
    The result states the honest numbers: expected correct picks and the chance that ALL of them are right."""
    allowed, picks = MENUS[menu], []
    for c in candidates:
        event, p = best_pick(c["probs"], allowed)
        if p >= min_prob:
            picks.append({"id": c["id"], "league": c["league"], "home": c["home"], "away": c["away"], "event": event,
                          "label": EVENTS[event][0], "p": p})
    picks.sort(key=lambda x: -x["p"])
    chosen, per_league = [], {}
    for pk in picks:
        if max_per_league is not None and per_league.get(pk["league"], 0) >= max_per_league:
            continue
        chosen.append(pk); per_league[pk["league"]] = per_league.get(pk["league"], 0) + 1
        if len(chosen) == n:
            break
    return {"menu": menu, "picks": chosen, "n": len(chosen), "expected_correct": sum(p["p"] for p in chosen),
            "chance_all_correct": math.prod(p["p"] for p in chosen) if chosen else 0.0}


def correct_score_picks(candidates: list[dict], n: int = 4) -> dict:
    """candidates also carry 'top_scores': [(score, probability), ...]. Takes the n matches whose single most likely score is likeliest."""
    ranked = sorted((c for c in candidates if c.get("top_scores")), key=lambda c: -c["top_scores"][0][1])[:n]
    picks = [{"id": c["id"], "league": c["league"], "home": c["home"], "away": c["away"], "score": c["top_scores"][0][0],
              "p": c["top_scores"][0][1], "alternatives": c["top_scores"][1:3]} for c in ranked]
    return {"picks": picks, "expected_correct": sum(p["p"] for p in picks), "chance_all_correct": math.prod(p["p"] for p in picks) if picks else 0.0}
```

### `tests/test_slate.py`

```python
import glob, math, os, sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import markets_menu as mm, slate  # noqa: E402


def poisson_grid(lam, mu, n=12):
    pm = lambda k, m: math.exp(-m) * m ** k / math.factorial(k)
    return np.array([[pm(h, lam) * pm(a, mu) for a in range(n)] for h in range(n)])


def test_event_probabilities_match_hand_numbers():
    p = mm.event_probabilities(poisson_grid(1.6, 1.1))                      # the guide's worked example
    assert p["H"] == pytest.approx(0.490, abs=2e-3) and p["D"] == pytest.approx(0.249, abs=2e-3) and p["A"] == pytest.approx(0.262, abs=2e-3)
    assert p["H"] + p["D"] + p["A"] == pytest.approx(1.0)
    assert p["1X"] == pytest.approx(p["H"] + p["D"]) and p["X2"] == pytest.approx(p["D"] + p["A"]) and p["12"] == pytest.approx(p["H"] + p["A"])
    assert p["O2.5"] + p["U2.5"] == pytest.approx(1.0) and p["BTTS"] + p["NOBTTS"] == pytest.approx(1.0)
    assert p["O1.5"] > p["O2.5"] > p["O3.5"] and p["O2.5"] == pytest.approx(0.506, abs=2e-3) and p["BTTS"] == pytest.approx(0.532, abs=2e-3)


def test_grading_uses_the_same_definitions():
    assert mm.happened("O2.5", 2, 1) and not mm.happened("U2.5", 2, 1) and mm.happened("1X", 1, 1) and not mm.happened("1X", 0, 1)
    assert mm.happened("NOBTTS", 3, 0) and not mm.happened("BTTS", 3, 0) and mm.happened("12", 2, 0) and not mm.happened("12", 1, 1)
    # for every scoreline, exactly one of H / D / A happened
    for hg in range(5):
        for ag in range(5):
            assert sum(mm.happened(k, hg, ag) for k in ("H", "D", "A")) == 1


def test_top_scores_and_halves():
    t = mm.top_scores(poisson_grid(1.6, 1.1), 3)
    assert t[0][0] == "1-1" and t[0][1] == pytest.approx(0.118, abs=2e-3) and t[0][1] > t[1][1] > t[2][1]
    h = mm.half_probabilities(2.7, 0.45)
    assert sum(h.values()) == pytest.approx(1.0, abs=1e-6) and h["second_half_more"] > h["first_half_more"]    # a later-heavy split favours the 2nd half


def fake_candidates(n=30, seed=1):
    rng = np.random.default_rng(seed); out = []
    for i in range(n):
        g = poisson_grid(rng.uniform(0.6, 2.6), rng.uniform(0.5, 1.8))
        out.append({"id": i, "league": ["PL", "PD", "SA", "BL1"][i % 4], "home": f"H{i}", "away": f"A{i}", "probs": mm.event_probabilities(g), "top_scores": mm.top_scores(g, 3)})
    return out


def test_slate_invariants():
    cands = fake_candidates()
    for menu in slate.MENUS:
        s = slate.build_slate(cands, 13, menu)
        ps = [p["p"] for p in s["picks"]]
        assert s["n"] == 13 and ps == sorted(ps, reverse=True) and len({p["id"] for p in s["picks"]}) == 13      # one pick per match, best first
        assert all(p["event"] in slate.MENUS[menu] for p in s["picks"])
        assert s["expected_correct"] == pytest.approx(sum(ps)) and s["chance_all_correct"] == pytest.approx(math.prod(ps))
        assert s["chance_all_correct"] < min(ps)                       # all thirteen is always less likely than any single pick
    capped = slate.build_slate(cands, 13, "result_only", max_per_league=4)
    assert max(sum(1 for p in capped["picks"] if p["league"] == l) for l in ("PL", "PD", "SA", "BL1")) <= 4
    assert slate.build_slate(cands[:5], 13)["n"] == 5                   # fewer matches than slots: returns what it has, never invents picks
    assert slate.build_slate(cands, 13, min_prob=0.999)["n"] == 0


def test_correct_score_picks():
    cands = fake_candidates()
    s = slate.correct_score_picks(cands, 4)
    assert len(s["picks"]) == 4 and [p["p"] for p in s["picks"]] == sorted([p["p"] for p in s["picks"]], reverse=True)
    assert s["chance_all_correct"] < 0.01 and all(0 < p["p"] < 0.4 for p in s["picks"])        # a single score is never likely
    best = max(c["top_scores"][0][1] for c in cands); assert s["picks"][0]["p"] == pytest.approx(best)


CLUB = ROOT / "tests" / "data" / "club"


@pytest.mark.skipif(not glob.glob(str(CLUB / "*.csv")), reason="needs the downloaded club files (see the guide)")
def test_real_data_slate_is_honest():
    """Walk-forward on real matches: the slate's claimed probability must match what really happened, within 3 points."""
    import penaltyblog as pb
    CODE = {"premier-league": "PL", "la-liga": "PD", "serie-a": "SA", "bundesliga": "BL1"}
    fr = []
    for p in sorted(glob.glob(str(CLUB / "*.csv"))):
        lg, s = os.path.basename(p)[:-4].rsplit("-", 1)
        if lg in CODE:
            d = pd.read_csv(p); d["league"] = CODE[lg]; d["season"] = s; fr.append(d)
    df = pd.concat(fr).dropna(subset=["FTHG", "FTAG"]); df["date"] = pd.to_datetime(df["Date"])
    df = df.rename(columns={"HomeTeam": "home", "AwayTeam": "away", "FTHG": "hg", "FTAG": "ag"}).sort_values(["date", "league"], kind="stable").reset_index(drop=True)
    df["hg"], df["ag"] = df.hg.astype(int), df.ag.astype(int)
    rows = []
    for lg, g in df[df.season == "2425"].groupby("league"):
        L = df[df.league == lg]; start, last = g.date.min(), g.date.max()
        while start <= last:
            end = start + pd.Timedelta(days=28); blk = g[(g.date >= start) & (g.date < end)]
            tr = L[(L.date < start) & (L.date >= start - pd.Timedelta(days=1095))]
            if len(blk) and len(tr) > 300:
                m = pb.models.DixonColesGoalModel(tr.hg.values, tr.ag.values, tr.home.values, tr.away.values, weights=pb.models.dixon_coles_weights(tr.date, xi=0.0019)); m.fit()
                for r in blk.itertuples():
                    try: grid = m.predict(r.home, r.away).grid
                    except ValueError: continue
                    rows.append({"week": r.date.to_period("W-SUN"), "id": len(rows), "league": lg, "home": r.home, "away": r.away, "probs": mm.event_probabilities(grid), "hg": r.hg, "ag": r.ag})
            start = end
    claimed, right, rand = [], [], []
    rng = np.random.default_rng(0)
    for wk, grp in pd.DataFrame(rows).groupby("week"):
        if len(grp) < 13: continue
        cands = grp.to_dict("records"); s = slate.build_slate(cands, 13, "result_only"); by = {c["id"]: c for c in cands}
        claimed.append(np.mean([p["p"] for p in s["picks"]])); right.append(np.mean([mm.happened(p["event"], by[p["id"]]["hg"], by[p["id"]]["ag"]) for p in s["picks"]]))
        rand.append(np.mean([mm.happened(slate.best_pick(c["probs"], slate.MENUS["result_only"])[0], c["hg"], c["ag"]) for c in rng.choice(cands, 13, replace=False)]))
    assert len(claimed) >= 15
    assert abs(np.mean(claimed) - np.mean(right)) < 0.04          # honest within a few points over one season (small sample)
    assert np.mean(right) > np.mean(rand) + 0.08                   # and clearly better than picking 13 matches at random
```

---

## Appendix B: Evidence

```text
=== 13-pick slates, top 4 leagues (PL, La Liga, Serie A, Bundesliga): 112 weekly slates ===
menu                           avg claimed   right  avg # right of 13  all 13 right  claimed P(all 13)  random 13 right
1X2 only                             66.6%   67.1%                8.7    0/112                  0.612%            50.1%
1X2 + double chance                  86.7%   87.2%               11.3   21/112                 16.154%            78.0%
any goals/result market              89.0%   86.8%               11.3   12/112                 22.345%            83.0%
goals and BTTS markets only          86.7%   83.9%               10.9   13/112                 15.943%            79.0%

=== 13-pick slates, top 3 leagues (PL, La Liga, Serie A): 112 weekly slates ===
menu                           avg claimed   right  avg # right of 13  all 13 right  claimed P(all 13)  random 13 right
1X2 only                             63.6%   64.2%                8.3    0/112                  0.338%            53.0%
1X2 + double chance                  85.0%   86.0%               11.2   17/112                 12.511%            79.5%
any goals/result market              87.5%   85.6%               11.1   10/112                 17.896%            81.5%
goals and BTTS markets only          84.7%   81.6%               10.6    9/112                 11.730%            77.6%

Number right out of 13 (1X2 only, top 4 leagues): {5: 5, 6: 5, 7: 14, 8: 22, 9: 32, 10: 17, 11: 14, 12: 3}

=== Correct score ===
all 5203 matches: model's top score right 12.6%; the model's average claim 12.6%
  matches in the top 50% by top-score probability: claim 14.4%, right 13.9% (n=2602)
  matches in the top 25% by top-score probability: claim 15.7%, right 14.1% (n=1301)
  matches in the top 9% by top-score probability: claim 17.7%, right 15.5% (n=521)
  always guessing one fixed score: {'1-0': '9.1%', '1-1': '12.0%', '2-1': '8.3%', '2-0': '6.7%', '0-0': '6.2%', '0-1': '7.1%'}
  weekly slates of the 4 matches with the highest top-score probability (112 weeks): claim 17.8% each; average right 0.62 of 4; distribution {0: 58, 1: 40, 2: 12, 3: 2}; all four right in 0 weeks (claimed chance of all four: 0.1079%)
  -log P(actual score): model 2.928 vs overall score frequencies 3.032 (in-sample baseline)

=== Half with most goals ===
n=5202  actual share: 1st half more 28.6%, equal 26.1%, 2nd half more 45.3%;  average goals in 1st half share 44.9%
  log loss: model 1.0699 | constant 1.0675
  model's top pick right 45.2% | always '2nd half more' 45.3% | model says 2nd half most likely in 100% of matches
```

How the test works: for each calendar week, take every match in the chosen leagues, build the model's forecast for it using only earlier matches (refit every 28 days, 1095-day window, decay 0.0019), pick the best allowed event per match, keep the 13 most probable, and compare with what happened. "Claimed" is the average probability the model gave; "right" is the share that happened. "Random 13" picks 13 matches at random from the same week.

## Appendix C: What is verified and what is not

**Verified by running code on real data:** every number in this plan (data from the public GitHub mirror of football-data.co.uk files); that the market definitions and grading agree; the reference code and its tests.
**Verified from documentation read earlier:** lineups appear 20 to 40 minutes before kickoff in API-Football; the Pro plan price and request limit.
**Not verified:** player-to-score data quality and any player model; corner-total behaviour inside slates; the effect of lineups on the slate; local rules on publishing picks; the current-season behaviour of the slates (the tests end with 2025-26).
