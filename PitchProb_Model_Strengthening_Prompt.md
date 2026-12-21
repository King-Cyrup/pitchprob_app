# PitchProb: Strengthen the Model's Weaknesses (Prompt for an AI Coding Agent)

**Written:** 7 December 2026. **Contains no code on purpose.** You are to design, implement and test the changes yourself, in the existing repository.

Copy everything from "BEGIN PROMPT" to "END PROMPT" into your agent.

---

## BEGIN PROMPT

You are a senior machine-learning and data engineer working on PitchProb, a football forecasting app. It trains Dixon-Coles goals models per league (using the `penaltyblog` library), writes probabilities for upcoming matches (Home/Draw/Away, Over 2.5, Both Teams To Score, and others), grades them after the matches, and shows a track record. Data comes from football-data.co.uk (results) and football-data.org (fixtures). A daily GitHub Actions job refreshes data, retrains, forecasts and grades. There is a SQLite database, a FastAPI service and a Next.js front end.

Your job is to **strengthen the model's real weaknesses, and to stop the project from drawing conclusions its data cannot support**. Read this whole prompt before you change anything.

### 1. Ground rules

1. **Inspect first.** You have not been shown the code. File names mentioned here (`tracker.py`, `predict.py`, `forecast_snapshots`, `daily_refresh.py`, `modeling.py`, `config.py`, the database tables) come from an owner's analysis and the README. Open the code, confirm what exists, and say where reality differs from this prompt. The repository is right when it disagrees with the prompt.
2. **Judge by proper scoring rules, not by accuracy.** The main numbers are log loss and ranked probability score for Home/Draw/Away, and log loss for the two-way markets. Accuracy ("share of top picks that were right") is a secondary, noisy statistic. Never tune anything to raise accuracy.
3. **Respect sample sizes.** Report every hit rate with a Wilson 95% interval. Do not state a conclusion that the interval does not support. Use the large walk-forward backtest (about 5,000 matches) for evidence about the model, and the live results only for monitoring.
4. **One decision rule for every change** (section 4). Nothing ships on a hunch.
5. **No leakage.** A forecast for a match may use only information that existed before that match. Every new feature or calibration must come with a test that proves it.
6. **Reversible.** Every change sits behind a setting, stores a model version on each forecast, and can be switched off without losing history.
7. **Free data only.** Do not add paid data sources, new infrastructure (queues, caches, external databases) or anything that costs money. Where a change needs paid data, write it up as a proposal and stop.
8. **Do not turn this into betting software.** No staking, no odds-based advice. Language on the site stays "forecast", "model's pick", "confidence". Never "tip", "lock", "banker", "guaranteed" or "sure".
9. **Never read or print secrets** (`.env`, tokens).
10. **Work in the order of section 3**, one work package at a time, tests green after each, one commit per package.

### 2. What the owner's analysis found, and how to read it

The owner's analysis reports: 56.4% of live top picks correct (110 of 195), 53.5% in the backtest (2,699 of 5,044), 1X2 log loss 0.962 against a 1.063 baseline, Over 2.5 and BTTS accuracy 56% and 53%, per-league live accuracy, no draw ever predicted, a possible grading flaw, and thin samples in the confidence bands.

Some of those points are real problems, some are normal behaviour of a good model, and some are overstated. Treat them like this:

| Point in the analysis | What the evidence supports | What to do |
|---|---|---|
| Live 56.4% against backtest 53.5% | The live interval is 49.4% to 63.2% and the backtest interval is 52.1% to 54.9%. The live figure sits inside the backtest's interval. This is not an improvement; it is consistent with the same model | Do not claim live performance is better. Report both with intervals |
| Log loss 0.962 against baseline 1.063 | A clear, real gain over the no-model forecast | Keep as the headline metric; track it on live data with an interval |
| **The tracker may grade the wrong forecast** (it joins grades to the current predictions table, which a re-run can overwrite) | **A real integrity problem.** If a forecast can be rewritten after kickoff, the whole track record, including the 195 live results, cannot be trusted | **Top priority (W1)** |
| The model never picks a draw; 0 of 41 live draws called | **Normal and not a flaw.** In a three-way model a draw is almost never the single most likely result. I tested on 5,203 real matches: the model's draw probability averaged 24.6% against 25.6% actual, so it is slightly low, not broken. Forcing draw calls lowered accuracy (52.3% as is; 51.1%, 49.8% and 47.2% when calling a draw whenever the draw probability reached 30%, 28% or 26%) | Do not force draw picks. Check whether the draw probability is calibrated and correct small bias only if log loss improves (W3). Live draws were 21.0% of matches (interval 15.9% to 27.3%); the long-run rate is about 25%, so the live share is within noise |
| Low-confidence bands hit 47.7% and 48.3% | A forecast of 40 to 50% that comes true 47.7% of the time is **calibrated**, not weak. The page just should not present these as confident picks | A "no pick" or "open match" label, not a model change (W7) |
| 60 to 70% band hit 74.2%; 70%+ band hit 69.2% on 13 picks | 9 of 13 has an interval of 42.4% to 87.3%. It says nothing about overconfidence | Require at least 100 graded picks per band before reading any band; use the backtest for calibration (W2) |
| League results: Serie A 67.5%, La Liga 64.1%, Bundesliga 52.8%, Premier League 49.0%, Ligue 1 48.4% | Intervals (n = 31 to 49): Serie A 52.0 to 79.9; La Liga 48.4 to 77.3; Bundesliga 37.0 to 68.0; Premier League 35.6 to 62.5; Ligue 1 32.0 to 65.2. All overlap. A chi-square test across the five leagues gives p = 0.28: **no evidence of real league differences**. Detecting a 5-point gap needs about 1,570 matches per league | Do not build league-specific fixes from the live data (W6). Test on the backtest instead |
| Over 2.5 and BTTS "limited validation"; Over 1.5 only 105 graded | Correct. Also, in my real-data test the raw BTTS forecast was **worse than a constant guess** before recalibration | Recalibrate and label until proven (W4, W2) |
| "Add injuries, lineups, referees, manager changes, xG" | Untested here, and some will not help: in a test on 1,137 Premier League forecasts a referee's card average added nothing for predicting yellow cards. Lineups and injuries need paid data | Prioritise by evidence (W8) |

### 3. Work packages (do them in this order)

#### W1. Make grading immutable: grade the forecast that existed before kickoff
**Why:** this decides whether any live number is real.
**Do:**
1. Find every place a forecast is written or overwritten (the prediction step, any re-run, any blending or recalibration step). Document how a re-run changes stored forecasts today.
2. Make sure each forecast that is published before kickoff is stored as an append-only snapshot: match, model version, time made, every probability, the inputs that matter. Snapshots are never updated or deleted by application code (enforce this in the database, not just in the application).
3. Define the graded forecast precisely: the latest snapshot created strictly before the match's kickoff. Store which snapshot was graded on each grade.
4. Change the tracker so grades, the Wilson intervals, the calibration bands and every API figure come from those snapshots, never from the mutable predictions table.
5. Forecasts made after kickoff must never be graded. A re-run after kickoff may create a record, but it must be marked as late and excluded.
6. Existing history: report how many of the 195 live graded matches can be traced to a genuine pre-kickoff snapshot. Those that cannot must be clearly flagged as "graded against a possibly rewritten forecast" and excluded from any claimed live accuracy. Do not delete them.

**Done when:** a test re-runs predictions after kickoff and shows the graded result and its probabilities do not change; a test shows a late snapshot is ignored; the live accuracy figure is recomputed from snapshots and compared with the old one, and the difference is reported.
**Do not:** rewrite or "repair" old forecasts.

#### W2. Fix the measurement
**Why:** most of the analysis's disagreements are measurement problems.
**Do:**
1. Report separately, always labelled: **backtest** (walk-forward, many matches) and **live** (graded snapshots, few matches). Never mix them in one figure.
2. For every market and for the top pick: the number of matches, the proper scoring rule against a baseline, accuracy with a Wilson 95% interval.
3. Calibration bands: compute them on the backtest. On live data show a band only when it holds at least 100 graded picks; otherwise show "too few to judge". Show the interval on every band.
4. Per league: show each league's backtest result with intervals. Show a note when comparing leagues that several comparisons were made at once (use a multiple-comparison correction for any "significantly different" claim).
5. Add a status per market (validated, experimental, not tested) from the rule in section 4, and show it wherever a market appears.
6. State on the Insights page the number of live matches needed before conclusions are drawn: about 1,070 matches to pin one accuracy to plus or minus 3 points, and about 1,570 per league to separate leagues 5 points apart. (The analysis's 500 to 1,000 is a sensible minimum for a single overall calibration.)

**Done when:** the tracker output cannot show a band or a league claim without its interval and sample size, and tests cover the interval and the "too few to judge" cases.

#### W3. Draw handling (calibration, not forcing)
**Do:**
1. Measure draw calibration on the backtest: group matches by the model's draw probability and compare the average forecast with how often a draw happened. Also check by league and by whether the match looks balanced.
2. If the draw probability is systematically low or high, try the smallest correction that fixes it (a recalibration of the Home/Draw/Away probabilities as a whole, learned only from earlier forecasts). Compare it with the current model using the decision rule. Any correction must keep the three probabilities adding to one and keep Home and Away ordered sensibly.
3. Do **not** make the model call draws as its top pick, and do not optimise accuracy. If a "draw-prone" indicator is useful, make it a label based on the draw probability and test that the label really is followed by more draws than usual.
4. Show the draw probability prominently on the match page. A 27% draw chance is information, even though it is not the top pick.

**Done when:** a short written finding says whether the draw probability needed correcting, with numbers and the decision-rule result.

#### W4. Recalibrate totals and Both Teams To Score
**Why:** in my real-data tests the raw Over 2.5 and BTTS probabilities were barely better than, or worse than, a constant guess in the most recent season, and recalibration gave clear gains (BTTS +0.0065 log loss; Over 2.5 +0.0047; Over 1.5 +0.0042, all with intervals above zero). Selecting the most confident picks over-claimed by 2 to 4 points when those markets were not recalibrated.
**Do:** learn a simple two-parameter recalibration for each of Over 1.5, Over 2.5, Over 3.5 and BTTS from the model's own earlier backtest forecasts; apply it only to new forecasts; refit monthly; store the version. Compare with the current version using the decision rule, per market. Check that recalibration never changes the order of forecasts.
**Done when:** each market has a decision and its status shown on the site.

#### W5. Ensembles: compare and decide
**Do:**
1. Compare the Dixon-Coles forecast with a blend of Dixon-Coles and Elo ratings (equal weights as the starting point; choose the weight on all test seasons except the newest, confirm on the newest). Use walk-forward backtests on the same matches.
2. Elo needs ratings that only use earlier matches. Prove it with a test that rewrites the future and shows an earlier match's rating is unchanged.
3. Apply the decision rule. Where the rule says adopt, switch it on and label every forecast with the model version, so live results of the blend and of plain Dixon-Coles are never mixed. Where the rule says shadow, compute and store it without showing it.
4. For national teams (Nations League), do not use the Elo blend unless it passes: in my test it did not help.
**Evidence to check your work against (club leagues, 3,458 matches):** the blend gained about 0.005 log loss and its interval stayed above zero.

#### W6. League differences: shrink, do not split
**Why:** the live league gaps are not statistically significant, and fitting separate corrections on tiny samples would add noise.
**Do:** on the backtest, test whether any league's calibration differs from the pooled one by more than chance, using partial pooling (each league's adjustment shrunk toward the shared one) rather than separate fits. Adopt a league adjustment only if the decision rule passes for that league and it does not make any other league worse by more than 0.005 log loss. If nothing passes, record that and leave the model unchanged.

#### W7. Confidence tiers and a "no clear pick" option (presentation, not modelling)
**Do:** define tiers from the **backtest**, not from live data: for example by the top outcome's probability and its lead over the runner-up, with each tier's historical hit rate and interval shown. Matches below a chosen lead are labelled "open match" and shown without a pick. The thresholds are chosen on all seasons except the newest and confirmed on the newest. The page never calls any tier "safe".
**Done when:** each tier shows its backtest hit rate with an interval; the "open match" label appears; tests check the tier boundaries.

#### W8. New information, in order of evidence (all in shadow first)
1. **Free, already available:** rest days and schedule congestion, form, season points and goal difference, head-to-head, shots on target balance, league goals per match. Combine with the goals model's probabilities in a small regularised model, evaluated in shadow. In my test this gave a gain of +0.0034 log loss with an interval from -0.0016 to +0.0085, so it is not yet proven. Promote it only when the decision rule says so.
2. **Referee tendencies:** low priority. They did not help with cards in my test. Test them only for goals and only if the earlier items are done.
3. **Lineups, injuries, suspensions, xG, manager changes:** these need paid or fragile data. Do not build them. Write a short proposal: data source, cost, history available, how it would be tested, and the exact decision rule. The owner decides.
**Done when:** each item has a result (adopt, shadow or reject) or a written proposal.

#### W9. Monitoring and drift
**Do:** each week, compare the rolling live log loss against the backtest's log loss with an interval; warn only when the live figure is outside the interval for several weeks. Warn if the share of forecasts using a stale model grows. Add the check to the daily job's log, not to the page.

### 4. The decision rule (use it for every change)

A change is **adopted** only if all hold:
- it was tested on at least 2,000 walk-forward matches (fewer for national teams: say so and treat the result as shadow);
- the average log-loss gain is at least 0.002;
- the 95% interval of the per-match gain (a paired bootstrap) lies entirely above zero;
- the ranked probability score does not get worse;
- no league gets worse by more than 0.005 log loss.

If the gain is positive but the interval touches zero, run it in **shadow**: compute and store it, show nothing, and re-test monthly. Otherwise **reject** it. Settings are chosen on all seasons except the newest, then confirmed on the newest; if the newest season disagrees, say so.

### 5. Constraints and quality bar
- Python 3.12 tested; keep the GitHub Actions job working. The daily job commits the database, so watch the file size: report its size and the git repository size before and after, and stop if the database grows beyond 25 MB or the repository by more than 10 MB a week.
- Keep every existing test green; add tests for every package (immutability, no leakage, intervals, thresholds).
- Do not remove existing features. Do not change the user-facing design except for the labels and notices this prompt requires.
- If anything in this prompt is wrong or impossible in this codebase, say so instead of working around it silently.

### 6. What to deliver

1. The changes, one commit per work package.
2. A report with: what you found in the code for each package; for every package the before and after numbers with intervals (backtest and live, labelled); the decision-rule result for W3 to W8; what you proposed but did not build; database and repository sizes before and after; test results.
3. A short list of questions for the owner, only where you need an answer.

### 7. Acceptance checklist
- [ ] Grading uses only the last pre-kickoff snapshot; re-running predictions cannot change a graded result; late forecasts are excluded; the old live results are flagged.
- [ ] Every hit rate in the tracker, API and site has a sample size and a Wilson interval; no band or league claim appears below its minimum sample.
- [ ] Draw probability calibration is measured; the model still never forces a draw pick; the finding is written.
- [ ] Over/Under and BTTS recalibration decided per market; markets show a status.
- [ ] Elo blend compared and decided with the rule; forecasts carry model versions.
- [ ] League adjustments tested with partial pooling; result recorded.
- [ ] Confidence tiers and the "open match" label come from backtest hit rates with intervals.
- [ ] Free features tested in shadow; paid-data ideas are proposals only.
- [ ] Monitoring warns only on sustained, interval-supported drift.
- [ ] Tests green; sizes reported; no secrets exposed.

## END PROMPT

---

## Notes for you (not part of the prompt)

- **Why the draw point is reframed:** not predicting draws is how three-way models work. Forcing them lowers accuracy and does not improve probabilities. The fix the prompt asks for is a check of whether the draw probability is honest.
- **Why league fixes are held back:** the live league figures (31 to 49 matches each) cannot tell leagues apart, so changing a league's settings from them would add noise.
- **The most important fix is W1.** If forecasts can be overwritten after kickoff, nothing the tracker says about live accuracy is reliable.
- **Evidence in this prompt** comes from my own tests on public match files (5,203 club matches for the draw and calibration checks, 3,458 for the Elo and recalibration gains, 288 Nations League matches) and from the figures in your analysis. The statistical intervals for your live numbers are computed from the counts you supplied.
