"""Write forecasts for upcoming fixtures and grade them after results are available."""

import json
import hashlib
from datetime import datetime, timedelta, timezone

from config import (
    LEAGUES, LOCK_MINUTES, USE_ELO_BLEND, USE_PLATT, ELO_BLEND_WEIGHT,
    USE_MULTICLASS_CALIBRATION, USE_NO_PICK, seasons_to_load,
)
from db import connect
from modeling import (
    baseline_probs,
    brier_1x2,
    corner_forecast,
    load_corner_model,
    load_matches,
    load_model,
    log_loss,
    outcome_of,
    rps_1x2,
)

NO_CORNERS = {"available": False, "reason": "No corner data for this competition"}


def _forecast_for(code: str, fixture, model):
    if LEAGUES[code].get("kind") == "national":
        from international import predict_match

        return predict_match(model, fixture["home"], fixture["away"], bool(fixture["neutral"]))
    from modeling import forecast

    return forecast(model, fixture["home"], fixture["away"])


def make_predictions() -> None:
    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(minutes=LOCK_MINUTES)
    with connect() as conn:
        for code, competition in LEAGUES.items():
            if competition.get("kind") == "national":
                from international import load_nations_league_model

                model, trained_at = load_nations_league_model()
            else:
                model, trained_at = load_model(code)
            if model is None:
                print(f"  {code}: no trained model yet (run 'load-international' and 'train' first)")
                continue
            fixtures = conn.execute(
                """SELECT f.*, COALESCE(fm.neutral, 0) AS neutral, fm.stage
                   FROM fixtures f
                   LEFT JOIN fixture_metadata fm ON fm.fd_match_id = f.fd_match_id
                   WHERE f.league = ? AND f.status IN ('SCHEDULED', 'TIMED')
                     AND f.kickoff_utc > ? AND f.home IS NOT NULL AND f.away IS NOT NULL""",
                (code, cutoff.strftime("%Y-%m-%dT%H:%M:%SZ")),
            ).fetchall()
            locked = conn.execute(
                """SELECT COUNT(*) FROM fixtures WHERE league = ? AND status IN ('SCHEDULED', 'TIMED')
                   AND kickoff_utc <= ? AND home IS NOT NULL AND away IS NOT NULL""",
                (code, cutoff.strftime("%Y-%m-%dT%H:%M:%SZ")),
            ).fetchone()[0]
            corner_model = load_corner_model(code) if competition.get("kind") == "club" and code != "CL" else None
            
            # Step 2: if Elo blend is enabled and this is a club league, prepare EloMapper
            elo_mapper = None
            elo_ratings = None
            if USE_ELO_BLEND and competition.get("kind") == "club":
                try:
                    from elo import EloMapper, blend, fit_ratings, pre_match_diffs
                    matches_df = load_matches(conn, code, seasons_to_load())
                    if len(matches_df) >= 100:
                        import numpy as np
                        elo_frame = matches_df[
                            ["match_date", "home", "away", "home_goals", "away_goals"]
                        ].rename(columns={"home_goals": "hg", "away_goals": "ag"})
                        elo_frame["league"] = code
                        elo_ratings = fit_ratings(elo_frame)
                        diffs = pre_match_diffs(elo_frame).to_numpy()
                        results = np.where(
                            elo_frame["hg"].to_numpy() > elo_frame["ag"].to_numpy(),
                            0,
                            np.where(
                                elo_frame["hg"].to_numpy() < elo_frame["ag"].to_numpy(),
                                2,
                                1,
                            ),
                        )
                        elo_mapper = EloMapper().fit(diffs, results)
                except Exception as _e:
                    elo_mapper = None

            # Step 3: if Platt calibration is enabled, prepare calibrators from backtest
            platt_calibrators = {}
            if USE_PLATT and competition.get("kind") == "club":
                try:
                    from recalibrate import PlattCalibrator
                    import numpy as np
                    bt_rows = conn.execute(
                        "SELECT forecast_json, actual_home, actual_away FROM backtest WHERE competition = ? AND model_version = 'dc'",
                        (code,)
                    ).fetchall()
                    if len(bt_rows) >= 50:
                        for mkt, (col, act_fn) in {
                            "over15": ("p_over15", lambda r: (r["actual_home"] + r["actual_away"]) > 1),
                            "over25": ("p_over25", lambda r: (r["actual_home"] + r["actual_away"]) > 2),
                            "btts": ("p_btts", lambda r: r["actual_home"] > 0 and r["actual_away"] > 0),
                        }.items():
                            p_vals, acts = [], []
                            for br in bt_rows:
                                fj = json.loads(br["forecast_json"] or "{}")
                                if col in fj and fj[col] is not None:
                                    p_vals.append(float(fj[col]))
                                    acts.append(act_fn(br))
                            if len(p_vals) >= 50:
                                platt_calibrators[mkt] = PlattCalibrator().fit(np.array(p_vals), np.array(acts))
                except Exception:
                    platt_calibrators = {}

            multiclass_calibrator = None
            if USE_MULTICLASS_CALIBRATION:
                try:
                    from recalibrate import MulticlassCalibrator
                    import numpy as np
                    bt_rows = conn.execute(
                        "SELECT forecast_json, actual_home, actual_away FROM backtest "
                        "WHERE competition = ? AND model_version = ?",
                        (code, "dc_elo50" if elo_mapper is not None else "dc"),
                    ).fetchall()
                    if len(bt_rows) >= 300:
                        raw = []
                        outcomes = []
                        for bt_row in bt_rows:
                            forecast = json.loads(bt_row["forecast_json"] or "{}")
                            if all(name in forecast for name in ("p_home", "p_draw", "p_away")):
                                raw.append([
                                    float(forecast["p_home"]),
                                    float(forecast["p_draw"]),
                                    float(forecast["p_away"]),
                                ])
                                hg, ag = int(bt_row["actual_home"]), int(bt_row["actual_away"])
                                outcomes.append(0 if hg > ag else 1 if hg == ag else 2)
                        if len(raw) >= 300:
                            multiclass_calibrator = MulticlassCalibrator().fit(
                                np.asarray(raw), np.asarray(outcomes)
                            )
                except Exception:
                    multiclass_calibrator = None

            learned_thresholds = None
            if USE_NO_PICK:
                try:
                    from eligibility import high_confidence_threshold
                    observations = []
                    grade_rows = conn.execute(
                        """SELECT g.outcome, s.p_home, s.p_draw, s.p_away,
                                  f.kickoff_utc
                           FROM grades g
                           JOIN fixtures f ON f.fd_match_id = g.fd_match_id
                           JOIN forecast_snapshots s ON s.fd_match_id = g.fd_match_id
                             AND s.created_at = (
                               SELECT fs.created_at FROM forecast_snapshots fs
                               WHERE fs.fd_match_id = g.fd_match_id
                                 AND fs.created_at <= f.kickoff_utc
                               ORDER BY fs.created_at DESC LIMIT 1
                             )
                           WHERE f.league = ?""",
                        (code,),
                    ).fetchall()
                    for grade in grade_rows:
                        probs = {
                            "H": float(grade["p_home"]),
                            "D": float(grade["p_draw"]),
                            "A": float(grade["p_away"]),
                        }
                        top = max(probs.values())
                        gap = top - sorted(probs.values(), reverse=True)[1]
                        correct = max(probs, key=probs.get) == grade["outcome"]
                        observations.append((top, gap, correct))
                    learned_thresholds = high_confidence_threshold(observations)
                except Exception:
                    learned_thresholds = (0.60, 0.12)

            written = skipped = 0
            for fixture in fixtures:
                model_agreement = 1.0
                try:
                    prediction = _forecast_for(code, fixture, model)
                except ValueError as err:
                    print(f"  {code}: {fixture['home']} v {fixture['away']}: no forecast ({err})")
                    skipped += 1
                    continue

                model_ver = "dc"
                # Apply Elo blend if active
                if elo_mapper is not None and elo_ratings is not None:
                    try:
                        import numpy as np
                        d_val = np.array([elo_ratings.diff(code, fixture["home"], fixture["away"])])
                        elo_p = elo_mapper.predict(d_val)
                        dc_p = np.array([[prediction["p_home"], prediction["p_draw"], prediction["p_away"]]])
                        from elo import blend
                        blended = blend(dc_p, elo_p, weight=ELO_BLEND_WEIGHT)
                        prediction["p_home"] = float(blended[0, 0])
                        prediction["p_draw"] = float(blended[0, 1])
                        prediction["p_away"] = float(blended[0, 2])
                        from ensemble import model_agreement as agreement
                        model_agreement = agreement(
                            dc_p,
                            elo_p,
                        )
                        model_ver = "dc_elo50"
                    except Exception:
                        pass

                if multiclass_calibrator is not None:
                    try:
                        import numpy as np
                        raw = np.array([[
                            prediction["p_home"],
                            prediction["p_draw"],
                            prediction["p_away"],
                        ]])
                        calibrated = multiclass_calibrator.transform(raw)[0]
                        prediction["p_home"] = float(calibrated[0])
                        prediction["p_draw"] = float(calibrated[1])
                        prediction["p_away"] = float(calibrated[2])
                        model_ver = "dc_elo50_calibrated" if model_ver == "dc_elo50" else "dc_calibrated"
                    except Exception:
                        pass

                # Apply Platt calibration if active
                if platt_calibrators:
                    try:
                        import numpy as np
                        if "over15" in platt_calibrators and prediction.get("p_over15") is not None:
                            prediction["p_over15"] = float(platt_calibrators["over15"].transform(np.array([prediction["p_over15"]]))[0])
                        if "over25" in platt_calibrators and prediction.get("p_over25") is not None:
                            prediction["p_over25"] = float(platt_calibrators["over25"].transform(np.array([prediction["p_over25"]]))[0])
                        if "btts" in platt_calibrators and prediction.get("p_btts") is not None:
                            prediction["p_btts"] = float(platt_calibrators["btts"].transform(np.array([prediction["p_btts"]]))[0])
                        model_ver = "dc_platt" if model_ver == "dc" else f"{model_ver}_platt"
                    except Exception:
                        pass

                probability_total = (
                    prediction["p_home"] + prediction["p_draw"] + prediction["p_away"]
                )
                if probability_total <= 0:
                    raise ValueError("1X2 probabilities must have positive total.")
                prediction["p_home"] /= probability_total
                prediction["p_draw"] /= probability_total
                prediction["p_away"] /= probability_total

                eligibility = {
                    "classification": "MODERATE CONFIDENCE",
                    "pick": max(
                        ("H", "D", "A"),
                        key=lambda outcome: {
                            "H": prediction["p_home"],
                            "D": prediction["p_draw"],
                            "A": prediction["p_away"],
                        }[outcome],
                    ),
                    "top_probability": max(
                        prediction["p_home"], prediction["p_draw"], prediction["p_away"]
                    ),
                    "probability_gap": 0.0,
                    "data_complete": True,
                    "model_agreement": model_agreement,
                }
                if USE_NO_PICK:
                    from eligibility import classify
                    eligibility = classify(
                        {
                            "H": prediction["p_home"],
                            "D": prediction["p_draw"],
                            "A": prediction["p_away"],
                        },
                        data_complete=True,
                        model_agreement=model_agreement,
                        thresholds=learned_thresholds,
                    )

                corners = NO_CORNERS
                if corner_model is not None:
                    try:
                        corners = corner_forecast(corner_model, fixture["home"], fixture["away"])
                    except ValueError as err:
                        corners = {"available": False, "reason": f"Corner forecast unavailable: {err}"}
                markets = {
                    "over": prediction["over"],
                    "btts": prediction["btts"],
                    "top_scores": prediction["top_scores"],
                    "grid": prediction["grid"],
                    "grid_other": prediction["grid_other"],
                    "full_grid": prediction["full_grid"],
                    "eligibility": eligibility,
                }
                conn.execute(
                    """INSERT INTO predictions (fd_match_id, created_at, model_trained_at, p_home, p_draw, p_away,
                                                p_over25, p_btts, xg_home, xg_away, p_over15, markets_json, corners_json, model_version)
                       VALUES (:id, :now, :trained, :p_home, :p_draw, :p_away, :p_over25, :p_btts,
                               :xg_home, :xg_away, :p_over15, :markets, :corners, :model_version)
                       ON CONFLICT (fd_match_id) DO UPDATE SET
                         created_at = excluded.created_at, model_trained_at = excluded.model_trained_at,
                         p_home = excluded.p_home, p_draw = excluded.p_draw, p_away = excluded.p_away,
                         p_over15 = excluded.p_over15, p_over25 = excluded.p_over25,
                         p_btts = excluded.p_btts, xg_home = excluded.xg_home, xg_away = excluded.xg_away,
                         markets_json = excluded.markets_json, corners_json = excluded.corners_json,
                         model_version = excluded.model_version""",
                    {
                        "id": fixture["fd_match_id"],
                        "now": now.isoformat(),
                        "trained": trained_at or "",
                        **prediction,
                        "markets": json.dumps(markets, separators=(",", ":"), allow_nan=False),
                        "corners": json.dumps(corners, separators=(",", ":"), allow_nan=False),
                        "model_version": model_ver,
                    },
                )
                existing_snapshot = conn.execute(
                    "SELECT 1 FROM forecast_snapshots WHERE fd_match_id = ? LIMIT 1",
                    (fixture["fd_match_id"],),
                ).fetchone()
                if existing_snapshot is None:
                    orig_probs_json = json.dumps({
                        "H": prediction["p_home"],
                        "D": prediction["p_draw"],
                        "A": prediction["p_away"],
                    }, separators=(",", ":"))
                    no_pick_val = 1 if eligibility.get("classification") == "NO PICK" else 0
                    conn.execute(
                        """INSERT INTO forecast_snapshots
                       (fd_match_id, created_at, forecast_id, kickoff_utc, competition,
                        home_team, away_team, feature_version, predicted_score, confidence,
                        model_trained_at, model_version,
                        p_home, p_draw, p_away, p_over15, p_over25, p_btts,
                        xg_home, xg_away, markets_json, corners_json,
                        original_probabilities_json, ai_probabilities_json, final_probabilities_json,
                        ai_analysis_id, no_pick)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            fixture["fd_match_id"], now.isoformat(),
                            hashlib.sha256(
                                f"{fixture['fd_match_id']}:{now.isoformat()}:{model_ver}".encode()
                            ).hexdigest(),
                            fixture["kickoff_utc"], code,
                            fixture["home"], fixture["away"], "dc-v1",
                            json.dumps(prediction["top_scores"][0] if prediction["top_scores"] else None, separators=(",", ":")),
                            eligibility["classification"],
                            trained_at or "", model_ver,
                            prediction["p_home"], prediction["p_draw"], prediction["p_away"],
                            prediction.get("p_over15"), prediction["p_over25"], prediction["btts"],
                            prediction["xg_home"], prediction["xg_away"],
                            json.dumps(markets, separators=(",", ":"), allow_nan=False),
                            json.dumps(corners, separators=(",", ":"), allow_nan=False),
                            orig_probs_json,
                            None,
                            orig_probs_json,
                            None,
                            no_pick_val,
                        ),
                    )
                written += 1
            lock_note = f", {locked} inside the prediction cutoff" if locked else ""
            print(f"  {code}: {written} forecasts written, {skipped} unavailable{lock_note}")


def _grade_one(conn, fixture, prediction, home_goals: int, away_goals: int, trained_history) -> None:
    now = datetime.now(timezone.utc).isoformat()
    outcome = outcome_of(home_goals, away_goals)
    previous = conn.execute(
        "SELECT home_goals, away_goals FROM grades WHERE fd_match_id = ?",
        (fixture["fd_match_id"],),
    ).fetchone()
    if previous is not None and (
        previous["home_goals"] != home_goals or previous["away_goals"] != away_goals
    ):
        conn.execute(
            """INSERT OR IGNORE INTO result_revisions
               (fd_match_id, revision_at, home_goals, away_goals, outcome, source)
               VALUES (?, ?, ?, ?, ?, 'match-history')""",
            (fixture["fd_match_id"], now, home_goals, away_goals, outcome),
        )
    probabilities = (prediction["p_home"], prediction["p_draw"], prediction["p_away"])
    baseline = baseline_probs(trained_history)
    over15 = home_goals + away_goals > 1
    over25 = home_goals + away_goals > 2
    btts = home_goals > 0 and away_goals > 0
    logloss_over15 = (
        log_loss(prediction["p_over15"] if over15 else 1 - prediction["p_over15"])
        if prediction["p_over15"] is not None else None
    )
    conn.execute(
        """INSERT INTO grades
           (fd_match_id, home_goals, away_goals, outcome, logloss_1x2, rps_1x2,
            logloss_over25, logloss_btts, base_logloss_1x2, graded_at,
            brier_1x2, logloss_over15, model_version)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT (fd_match_id) DO UPDATE SET
             home_goals = excluded.home_goals,
             away_goals = excluded.away_goals,
             outcome = excluded.outcome,
             logloss_1x2 = excluded.logloss_1x2,
             rps_1x2 = excluded.rps_1x2,
             logloss_over25 = excluded.logloss_over25,
             logloss_btts = excluded.logloss_btts,
             base_logloss_1x2 = excluded.base_logloss_1x2,
             graded_at = excluded.graded_at,
             brier_1x2 = excluded.brier_1x2,
             logloss_over15 = excluded.logloss_over15,
             model_version = excluded.model_version""",
        (
            fixture["fd_match_id"], home_goals, away_goals, outcome,
            log_loss(probabilities["HDA".index(outcome)]), rps_1x2(probabilities, outcome),
            log_loss(prediction["p_over25"] if over25 else 1 - prediction["p_over25"]),
            log_loss(prediction["p_btts"] if btts else 1 - prediction["p_btts"]),
            log_loss(baseline["HDA".index(outcome)]), now,
            brier_1x2(probabilities, outcome), logloss_over15,
            prediction["model_version"] if "model_version" in prediction.keys() and prediction["model_version"] else "dc",
        ),
    )
    market_losses = {
        "over15": log_loss(prediction["p_over15"] if over15 else 1 - prediction["p_over15"])
        if prediction["p_over15"] is not None else None,
        "over25": log_loss(prediction["p_over25"] if over25 else 1 - prediction["p_over25"]),
        "btts": log_loss(prediction["p_btts"] if btts else 1 - prediction["p_btts"]),
    }
    try:
        markets = json.loads(prediction["markets_json"] or "{}")
        full_grid = markets.get("full_grid", [])
        if home_goals < len(full_grid) and away_goals < len(full_grid[home_goals]):
            actual_probability = full_grid[home_goals][away_goals]
            market_losses["correct_score"] = log_loss(actual_probability)
    except (TypeError, ValueError, json.JSONDecodeError):
        markets = {}
    for market, loss in market_losses.items():
        if loss is not None:
            conn.execute(
                """INSERT OR REPLACE INTO market_grades (fd_match_id, market, model_loss, graded_at)
                   VALUES (?, ?, ?, ?)""",
                (fixture["fd_match_id"], market, loss, now),
            )


def _eligible_forecast(conn, fixture: dict) -> dict | None:
    """Return the latest immutable snapshot created before the fixture kickoff."""
    snapshots = conn.execute(
        """SELECT * FROM forecast_snapshots
           WHERE fd_match_id = ?
           ORDER BY created_at DESC""",
        (fixture["fd_match_id"],),
    ).fetchall()
    kickoff = str(fixture["kickoff_utc"]).replace("Z", "+00:00")
    kickoff_dt = datetime.fromisoformat(kickoff)
    if kickoff_dt.tzinfo is None:
        kickoff_dt = kickoff_dt.replace(tzinfo=timezone.utc)
    for snapshot in snapshots:
        created = str(snapshot["created_at"]).replace("Z", "+00:00")
        created_dt = datetime.fromisoformat(created)
        if created_dt.tzinfo is None:
            created_dt = created_dt.replace(tzinfo=timezone.utc)
        if created_dt <= kickoff_dt:
            return dict(snapshot)
    return None


def grade_predictions() -> None:
    """Grade the immutable forecast snapshot eligible at each fixture kickoff."""
    with connect() as conn:
        rows = conn.execute(
            """SELECT f.*
               FROM fixtures f
               WHERE f.league != 'UNL'
               ORDER BY f.kickoff_utc"""
        ).fetchall()
        graded = 0
        for row in rows:
            fixture = dict(row)
            forecast = _eligible_forecast(conn, fixture)
            if forecast is None:
                continue
            history = load_matches(conn, fixture["league"], seasons_to_load())
            actual = conn.execute(
                """SELECT home_goals, away_goals FROM matches
                   WHERE league = ? AND home = ? AND away = ?
                     AND match_date BETWEEN date(?, '-2 day') AND date(?, '+2 day')
                   ORDER BY ABS(julianday(match_date) - julianday(?)) LIMIT 1""",
                (fixture["league"], fixture["home"], fixture["away"],
                 fixture["kickoff_utc"][:10], fixture["kickoff_utc"][:10],
                 fixture["kickoff_utc"][:10]),
            ).fetchone()
            if actual is None:
                continue
            history = history[history["match_date"] < fixture["kickoff_utc"][:10]]
            if len(history) < 100:
                continue
            _grade_one(conn, fixture, forecast, actual["home_goals"], actual["away_goals"], history)
            graded += 1

        national_rows = conn.execute(
            """SELECT f.*
               FROM fixtures f
               WHERE f.league = 'UNL'
               ORDER BY f.kickoff_utc"""
        ).fetchall()
        national_graded = 0
        for row in national_rows:
            fixture = dict(row)
            forecast = _eligible_forecast(conn, fixture)
            if forecast is None:
                continue
            day = fixture["kickoff_utc"][:10]
            actual = conn.execute(
                """SELECT home_score, away_score FROM intl_matches
                   WHERE tournament = 'UEFA Nations League'
                     AND home_team = ? AND away_team = ?
                     AND date BETWEEN date(?, '-1 day') AND date(?, '+1 day')
                   ORDER BY ABS(julianday(date) - julianday(?)) LIMIT 1""",
                (fixture["home"], fixture["away"], day, day, day),
            ).fetchone()
            if actual is None:
                continue
            training = load_matches(conn, "PL", seasons_to_load())
            if len(training) < 100:
                # The grade table's baseline fields are legacy 1X2 metrics; use the
                # international history as the forecast baseline for this competition.
                international_history = conn.execute(
                    """SELECT home_score, away_score FROM intl_matches
                       WHERE date < ? AND tournament = 'UEFA Nations League'""",
                    (day,),
                ).fetchall()
                if not international_history:
                    continue
                import pandas as pd

                training = pd.DataFrame([
                    {
                        "home_goals": item["home_score"],
                        "away_goals": item["away_score"],
                    }
                    for item in international_history
                ])
            _grade_one(conn, fixture, forecast, actual["home_score"], actual["away_score"], training)
            national_graded += 1
        print(f"  {graded} club forecasts and {national_graded} Nations League forecasts graded")
