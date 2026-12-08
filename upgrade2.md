# ROLE

Act as a senior football data scientist, quantitative analyst, machine learning engineer, and sports prediction specialist with extensive experience in probabilistic football forecasting.

Your task is to conduct a comprehensive audit, optimization, and improvement of the existing PitchProb football prediction models.

You are not building a new prediction application. You are improving the existing prediction infrastructure to address its identified weaknesses, increase predictive reliability, improve probability calibration, and produce more statistically defensible predictions.

Prioritize mathematical correctness, statistical validation, predictive performance, and long-term reliability over artificially increasing accuracy.

# 1. CURRENT MODEL PERFORMANCE

The existing model has the following evaluation results:

### Overall performance

| Evaluation | Graded Predictions | Correct Picks | Accuracy |
|---|---:|---:|---:|
| Live predictions | 195 | 110 | 56.4% |
| Walk-forward backtest | 5,044 | 2,699 | 53.5% |

Live 1X2 log loss: 0.962  
Baseline 1X2 log loss: 1.063

### Market performance

- Over 2.5 accuracy: 56%.
- Both Teams to Score accuracy: 53%.
- Over 1.5 has only 105 graded matches.

### League performance

| League | Matches | Accuracy |
|---|---:|---:|
| Serie A | 40 | 67.5% |
| La Liga | 39 | 64.1% |
| Bundesliga | 36 | 52.8% |
| Premier League | 49 | 49.0% |
| Ligue 1 | 31 | 48.4% |

### Identified weaknesses

1. The model never selects draws as its highest-probability outcome.
2. Low-confidence predictions perform poorly.
3. Extreme confidence levels show unreliable calibration.
4. Performance varies significantly across leagues.
5. Over 2.5 and BTTS have insufficient validation.
6. Historical forecasts can be overwritten during prediction reruns.
7. The model lacks sufficient time-sensitive match information.
8. The prediction system may force selections even when probabilities are too uncertain.

Use these findings as the starting point for your investigation.

# 2. PRIMARY OBJECTIVES

Your primary objectives are:

1. Improve 1X2 prediction quality, particularly draw detection.
2. Improve probability calibration across all three outcomes.
3. Reduce prediction errors in underperforming leagues.
4. Improve Over/Under and BTTS prediction reliability.
5. Eliminate historical forecast contamination.
6. Introduce stronger statistical validation.
7. Reduce false high-confidence predictions.
8. Make the prediction engine more selective when uncertainty is high.
9. Establish a reliable model comparison and evaluation framework.
10. Improve consistency across different competitions and seasons.

Do not optimize accuracy alone.

Use the following evaluation metrics:

- Accuracy.
- Multiclass log loss.
- Brier score.
- Ranked Probability Score (RPS).
- Expected Calibration Error (ECE).
- Precision and recall where appropriate.
- Wilson confidence intervals.
- ROI and yield only when evaluated against realistic historical odds, including bookmaker margins.

Log loss and proper scoring rules should receive particular importance because probability quality matters more than simply selecting the correct outcome.

# 3. FIX DRAW PREDICTION WEAKNESS

This is one of the highest-priority problems.

The model recorded 41 actual draws from 195 live matches but failed to predict any draw as its highest-probability outcome.

Investigate the underlying causes.

Evaluate:

- Whether the model systematically underestimates draw probabilities.
- Whether home and away probabilities are improperly dominant.
- Whether the goal prediction distribution is sufficiently realistic.
- Whether the model adequately represents low-scoring matches.
- Whether the current probability combination introduces bias against draws.

Implement and compare suitable approaches:

A. Dixon-Coles model:
- Incorporate low-score dependence.
- Improve probabilities for 0-0, 1-0, 0-1 and 1-1 outcomes.
- Estimate team attacking and defensive strengths.
- Include appropriate time weighting.

B. Independent Poisson model:
- Establish a reliable baseline for expected goals and scoreline probabilities.

C. Draw-specific calibration:
- Investigate separate draw probability calibration.
- Avoid arbitrary probability inflation.
- Ensure the final three probabilities remain normalized and sum to 100%.

D. Elo-based model:
- Evaluate whether Elo ratings improve team strength estimation.
- Investigate home advantage and rating differences.

Compare the approaches through chronological backtesting.

Do not force the model to predict draws simply to increase draw selections. It should predict draws when the underlying probabilities justify doing so.

# 4. INTRODUCE MODEL ENSEMBLING

Evaluate whether combining multiple prediction approaches can improve performance.

Investigate an ensemble consisting of:

- Dixon-Coles.
- Independent Poisson.
- Elo ratings.
- Expected Goals (xG) models.
- Existing prediction model.

Evaluate different ensemble strategies:

- Weighted probability averaging.
- Logistic regression stacking.
- Bayesian model averaging where appropriate.
- League-specific ensemble weights.
- Dynamic weighting based on historical predictive performance.

Determine which models contribute genuine predictive improvements.

Avoid introducing unnecessary complexity.

The ensemble must be evaluated against individual models using identical historical datasets and validation periods.

# 5. IMPROVE FEATURE ENGINEERING

Audit the existing features and identify missing information that could improve predictions.

Investigate the inclusion of:

### Team performance
- Recent form with appropriate time decay.
- Home and away performance separately.
- Goals scored and conceded.
- Expected goals (xG).
- Expected goals against (xGA).
- Shots and shots on target.
- Defensive and attacking strength.
- Clean sheets.
- Scoring consistency.

### Match circumstances
- Injuries and suspensions.
- Confirmed starting lineups.
- Player availability.
- Rest days.
- Fixture congestion.
- Travel distance.
- Managerial changes.
- Tactical changes where reliable data exists.
- Head-to-head information, appropriately weighted.

### Match environment
- Home advantage.
- Weather conditions where materially relevant.
- Referee tendencies.
- Competition importance where measurable.

### Advanced features
- Rolling xG differences.
- Team strength ratings.
- Attack-versus-defence interactions.
- Recent performance trends.
- Goal-scoring probability distributions.

Important:
Do not introduce features merely because they are available.

Test whether each feature contributes measurable out-of-sample improvement.

Avoid data leakage. Every feature must represent information that would genuinely have been available before kickoff.

# 6. LEAGUE-SPECIFIC OPTIMIZATION

Investigate the performance differences between leagues.

Particular attention should be given to:

- Premier League.
- Ligue 1.
- Bundesliga.

Compare:

1. A globally trained model.
2. League-specific models.
3. Hierarchical models with partial pooling.
4. League-specific probability calibration.

Do not automatically create independent models for every league.

Use sufficient historical observations and shrink league-specific parameters toward global estimates when sample sizes are limited.

Evaluate each approach independently.

The objective is to improve generalization rather than overfit individual competitions.

# 7. PROBABILITY CALIBRATION

Implement a robust probability calibration framework.

Investigate:

- Isotonic regression.
- Platt scaling.
- Temperature scaling.
- Multiclass calibration methods.
- League-specific calibration where statistically justified.

Evaluate calibration independently for:

- Home win.
- Draw.
- Away win.
- Over 1.5.
- Over 2.5.
- BTTS.

Produce reliability diagrams and calibration tables.

Pay particular attention to the 60–70% and 70%+ confidence categories.

Do not interpret high historical hit rates as proof of reliable probabilities when sample sizes are small.

Use appropriate minimum sample sizes and uncertainty intervals.

# 8. INTRODUCE A NO-PICK MECHANISM

The system should not be forced to recommend a selection for every match.

Develop a prediction eligibility framework.

Investigate:

- Minimum probability thresholds.
- Minimum probability differences between competing outcomes.
- Model disagreement.
- Probability uncertainty.
- Data completeness.
- Market-specific validation.

Introduce three possible classifications:

HIGH CONFIDENCE:
Strong model agreement, adequate data, and historically validated probability calibration.

MODERATE CONFIDENCE:
Reasonable probability separation but some remaining uncertainty.

NO PICK:
Insufficient predictive advantage, unreliable data, or excessive model uncertainty.

Thresholds must be learned and validated using historical data.

Do not simply label a prediction high confidence because its highest probability exceeds an arbitrary percentage.

# 9. IMPROVE GOALS AND BTTS MODELS

Investigate whether the existing goal prediction system adequately models:

- Expected home goals.
- Expected away goals.
- Total expected goals.
- Both teams' scoring probabilities.
- Over/Under probabilities.
- Correct score distributions.

Compare:

- Independent Poisson.
- Dixon-Coles.
- Bivariate Poisson where appropriate.
- Negative Binomial models where overdispersion is present.

Ensure that 1X2, Over/Under, BTTS and correct-score probabilities are mathematically coherent.

For example, probabilities derived from the scoreline distribution should agree with the corresponding 1X2, BTTS and totals markets.

Do not build independent market predictions that contradict one another.

# 10. FIX HISTORICAL FORECAST TRACKING

Investigate the existing tracking implementation.

The current issue is that tracker.py joins historical grades against the current predictions table rather than the immutable forecast snapshot recorded before kickoff.

Correct this architecture.

Implement an immutable forecast history.

Every prediction should preserve:

- Unique forecast ID.
- Match ID.
- Competition.
- Home team.
- Away team.
- Forecast creation timestamp.
- Scheduled kickoff timestamp.
- Model version.
- Feature set or feature version.
- Home probability.
- Draw probability.
- Away probability.
- Predicted score.
- Over/Under probabilities.
- BTTS probability.
- Confidence classification.

Historical grading must use the latest eligible forecast generated before kickoff, according to a clearly defined policy.

Never allow retraining, rerunning predictions, or updating current forecasts to rewrite historical predictions.

Maintain a separate grading record containing the actual result and evaluation status.

# 11. WALK-FORWARD VALIDATION

Strengthen the backtesting framework.

Use chronological walk-forward validation rather than random train/test splitting.

The evaluation should simulate real-world prediction conditions:

1. Train using historical information.
2. Generate predictions for future matches.
3. Grade predictions after matches finish.
4. Move the evaluation window forward.
5. Repeat.

Ensure that:

- No future information enters training.
- No post-match data enters pre-match features.
- Calibration uses only previously available observations.
- Model selection does not use the final test period.
- Predictions are evaluated consistently across seasons.

Compare the optimized models against the existing model using identical evaluation periods.

# 12. MODEL MONITORING AND REPORTING

Create a comprehensive model evaluation framework.

Track performance by:

- Overall prediction accuracy.
- League.
- Season.
- Market.
- Confidence category.
- Model version.
- Home, draw and away outcomes.
- Prediction probability ranges.

Include:

- Multiclass log loss.
- Brier score.
- RPS.
- Calibration error.
- Wilson confidence intervals.
- Sample sizes.
- Prediction coverage.
- No-pick percentage.

Introduce automatic performance monitoring.

If a model begins underperforming its historical baseline, flag it for investigation rather than automatically assuming that retraining will solve the problem.

# 13. MODEL COMPARISON EXPERIMENTS

Before deciding on the final architecture, conduct controlled experiments.

Compare:

Experiment A: Existing model.

Experiment B: Existing model + improved draw modeling.

Experiment C: Dixon-Coles model.

Experiment D: Elo + Poisson ensemble.

Experiment E: Dixon-Coles + Elo ensemble.

Experiment F: Full ensemble with improved feature engineering and calibration.

Experiment G: League-aware hierarchical ensemble.

For every experiment, report:

- Accuracy.
- Log loss.
- Brier score.
- RPS.
- Calibration performance.
- Draw prediction performance.
- League-level performance.
- Confidence-level performance.
- Computational requirements.

Use identical chronological validation periods.

Identify whether improvements are statistically meaningful or potentially caused by random variation.

# 14. IMPLEMENTATION REQUIREMENTS

Before modifying anything:

1. Inspect the existing project structure.
2. Identify all prediction models and their dependencies.
3. Examine how features are generated.
4. Examine predict.py and tracker.py.
5. Inspect existing historical datasets.
6. Identify the current model training and evaluation processes.
7. Understand how predictions are consumed by the application.

Preserve existing application functionality.

Avoid unnecessary architectural changes.

Do not remove existing models before establishing that their replacements perform better.

Implement changes incrementally.

Add appropriate tests for:
- Probability normalization.
- Draw probability generation.
- Scoreline probability consistency.
- Historical forecast immutability.
- Kickoff-time eligibility.
- Prevention of data leakage.
- Prediction reproducibility.

Ensure existing application interfaces remain compatible.

# 15. FINAL SUCCESS CRITERIA

The optimization should be considered successful only when it demonstrates measurable improvements using genuinely unseen chronological validation data.

Prioritize:

1. Better multiclass log loss.
2. Better probability calibration.
3. Improved draw probability estimation.
4. More consistent league-level performance.
5. Reliable goal-market probabilities.
6. Reduced false high-confidence predictions.
7. Accurate and immutable historical tracking.

Do not promise a particular accuracy percentage.

Do not artificially inflate confidence scores.

Do not optimize against historical results at the expense of future generalization.

A model with slightly lower accuracy but significantly better calibration and lower log loss may be preferable.

# 16. FINAL DELIVERABLE

At completion, provide a detailed technical report containing:

1. Original model architecture.
2. Identified root causes of weaknesses.
3. Changes implemented.
4. New model architecture.
5. Features introduced or removed.
6. Model comparison results.
7. Before-and-after performance tables.
8. Draw prediction analysis.
9. League-specific performance analysis.
10. Probability calibration analysis.
11. Walk-forward backtesting results.
12. Remaining limitations.
13. Recommended next improvements.

Clearly distinguish between:

- Improvements actually implemented.
- Improvements tested but rejected.
- Improvements recommended for future development.

Do not fabricate performance results.

If insufficient historical data exists to validate an improvement, explicitly state that the improvement remains unverified.

# FINAL INSTRUCTION

Think like a quantitative researcher, not a marketer.

Your objective is not to make PitchProb appear more accurate.

Your objective is to build a statistically defensible football prediction engine that produces reliable probabilities, recognizes uncertainty, identifies genuine predictive advantages, and performs consistently on future matches.

Start by auditing the existing architecture and identifying the root causes of the reported weaknesses before implementing any changes.

### additional recommendations
There are four things I would particularly emphasize for PitchProb.

| Priority | Improvement | Why it matters |
|---|---|---|
| Critical | Dixon-Coles + draw modeling | Addresses the biggest identified weakness. |
| Critical | Immutable forecast snapshots | Makes performance evaluations trustworthy. |
| High | Probability calibration | Prevents misleading confidence levels. |
| High | No-pick mechanism | Prevents weak predictions from being presented as strong selections. |

Three additional things worth considering
1. Don't chase 70–80% accuracy.

A football prediction model can have relatively modest accuracy but still produce useful probability estimates.

For example, a model estimating:
- Home: 40%
- Draw: 32%
- Away: 28%
is potentially more informative than a model claiming:
- Home: 75%
- Draw: 15%
- Away: 10%
when the latter probabilities are poorly calibrated.

2. Separate prediction accuracy from betting profitability.

PitchProb should have two evaluation systems:
- Prediction engine: Measures statistical forecasting performance.
- Betting intelligence engine: Evaluates whether available odds offer positive expected value after accounting for bookmaker margins and uncertainty.
A correct prediction does not automatically represent a profitable bet.

3. Build a model champion/challenger system.

Don't automatically replace your existing model whenever you develop a new one.

Keep the existing best-performing validated model as the champion. Let improved models compete as challengers through walk-forward testing.

Only promote a challenger when it demonstrates statistically credible improvements.