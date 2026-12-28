# PitchProb AI Intelligence Engine

## Final System Design

**Document type:** Technical system design\
**Project:** PitchProb\
**AI provider:** OpenRouter (LLM API) — amended 2026-12-28\
**Primary objective:** Improve football prediction quality through
AI-assisted match intelligence, mathematical modelling, probability
validation, and continuous evaluation.

> **Amendment (2026-12-28):** the AI provider was switched from the xAI Grok
> API to OpenRouter (`ai_client.py`, chat-completions with strict JSON-schema
> structured output). All references to "Grok" in this document should now be
> read as "the AI analysis provider". Contracts, budget caps, decision
> gating, caching, and the immutable-snapshot architecture are unchanged;
> the daily request cap was raised from 13 to 22.

------------------------------------------------------------------------

## 1. Executive Summary

PitchProb will introduce an **AI Intelligence Engine** that works
alongside the existing football prediction models.

The system will combine:

-   Existing Python prediction models.
-   Football data from football-data.co.uk and football-data.org.
-   Football modelling tools from `penaltyblog`.
-   Contextual analysis through the xAI Grok API.
-   A decision and validation engine that evaluates whether AI-supported
    adjustments are justified.
-   Historical tracking and walk-forward evaluation.

This is not intended to be a standalone chatbot. It is a hybrid
prediction system in which mathematical models generate the underlying
probabilities, Grok provides contextual analysis, and a deterministic
decision engine controls whether any proposed changes are accepted.

The system must demonstrate measurable out-of-sample improvements before
AI-assisted predictions replace the existing production predictions.

## 2. Product Requirements

### 2.1 Operating modes

The AI agent must support both:

1.  **Automatic analysis:** Automatically analyze eligible upcoming
    matches.
2.  **On-demand analysis:** Allow a user to request analysis of a
    specific match from PitchProb.

### 2.2 Supported competitions

Initial competition coverage:

1.  English Premier League
2.  Spanish La Liga
3.  Italian Serie A
4.  German Bundesliga
5.  French Ligue 1
6.  UEFA Champions League

Competition and team identifiers must be normalized across all data
providers to prevent duplicate or mismatched records.

### 2.3 Supported prediction markets

  -----------------------------------------------------------------------
  Category                            Markets
  ----------------------------------- -----------------------------------
  Match result                        Home win, Draw, Away win (1X2)

  Goal totals                         Over/Under 1.5, 2.5, 3.5

  Both teams to score                 BTTS Yes/No

  Correct score                       Scoreline probabilities and leading
                                      score candidates

  Combinations                        Double Chance

  Corners                             Match corner totals and Over/Under
                                      markets where data supports them

  Player goalscorer                   Anytime goalscorer probabilities
                                      where player and lineup data
                                      supports them
  -----------------------------------------------------------------------

**Data limitation:** The existing sources may not provide all the
information required for corners and player goalscorer markets. These
markets must remain disabled or clearly marked as unavailable until
suitable, sufficiently complete data is integrated.

### 2.4 Core product principles

-   Do not fabricate missing data.
-   Do not allow an LLM to invent or arbitrarily change probabilities.
-   Do not force a prediction when evidence is insufficient.
-   Preserve every forecast as an immutable historical record.
-   Prevent pre-match predictions from using post-kickoff information.
-   Evaluate every model using chronological, out-of-sample validation.
-   Separate prediction quality from betting profitability.
-   Clearly distinguish model outputs, AI analysis, and final validated
    predictions.

------------------------------------------------------------------------

## 3. Technology Stack

  -----------------------------------------------------------------------
  Layer                   Technology              Responsibility
  ----------------------- ----------------------- -----------------------
  Frontend                Next.js                 User interface,
                                                  fixtures, predictions,
                                                  AI analysis and
                                                  dashboards

  Backend API             Python / FastAPI        API endpoints and
                                                  orchestration

  Prediction models       Python                  Existing models and new
                                                  statistical models

  AI provider             xAI Grok API            Contextual match
                                                  analysis and structured
                                                  recommendations

  Football data           football-data.co.uk     Historical results,
                                                  match statistics and
                                                  available odds

  Football data           football-data.org       Fixtures, competitions,
                                                  teams and results

  Modelling library       `penaltyblog`           Football probability
                                                  modelling, including
                                                  Poisson-family and
                                                  Dixon-Coles approaches

  Initial database        SQLite                  Development and initial
                                                  persistence

  Future database         PostgreSQL              Production persistence
                                                  and concurrent
                                                  workloads

  Optional analytics      Streamlit               Internal model
                                                  monitoring and research
                                                  dashboard

  Frontend hosting        Vercel (recommended)    Next.js deployment

  Backend hosting         Render or Railway       FastAPI and background
                          (recommended)           services
  -----------------------------------------------------------------------

### 3.1 Hosting clarification

Streamlit is primarily a platform for Streamlit applications. The
existing deployment must be audited before deciding whether it can
continue hosting any part of PitchProb.

Recommended target deployment:

-   Next.js frontend: Vercel.
-   FastAPI backend: Render or Railway.
-   Prediction and AI services: deployed with or alongside FastAPI,
    depending on workload.
-   Database: SQLite during early development, with a planned PostgreSQL
    migration.
-   Streamlit: optional internal analytics dashboard.

Do not assume the current hosting arrangement can support all services
until it has been inspected.

### 3.2 Grok API access

Use the official xAI API. Create an API account, configure billing,
generate an API key, and store the key as a server-side secret.

Environment variable:

``` env
XAI_API_KEY=your_secret_key
```

Requirements:

-   Never expose the key in browser code.
-   Never commit the key to source control.
-   Never store the key in the application database.
-   Use environment-specific secrets in deployment.
-   Select the Grok model after evaluating available models for
    structured-output reliability, reasoning quality, latency, and cost.
-   Verify current API endpoints, model identifiers, and pricing against
    official xAI documentation during implementation.

------------------------------------------------------------------------

## 4. High-Level Architecture

``` text
                         PITCHPROB
                             |
                      NEXT.JS FRONTEND
                             |
                       FASTAPI BACKEND
                             |
                  AI INTELLIGENCE ENGINE
                             |
          +------------------+------------------+
          |                  |                  |
       GROK AI           DATA ENGINE        MODEL ENGINE
          |                  |                  |
     Match analysis      Football APIs      Existing models
     Context research    Historical data    Dixon-Coles
     News assessment     Team statistics    Elo / Poisson
     Model review        Fixtures           penaltyblog
          |                  |                  |
          +------------------+------------------+
                             |
                      DECISION ENGINE
                             |
                   PREDICTION VALIDATOR
                             |
                    FINAL PROBABILITIES
                             |
                     PITCHPROB DATABASE
                             |
                    PERFORMANCE TRACKER
```

### 4.1 Component responsibilities

  -----------------------------------------------------------------------
  Component                           Responsibility
  ----------------------------------- -----------------------------------
  Next.js frontend                    Display fixtures, predictions,
                                      confidence, AI analysis and
                                      performance

  FastAPI backend                     Authenticate requests, coordinate
                                      services and expose application
                                      endpoints

  Data engine                         Retrieve, normalize, validate and
                                      prepare football data

  Model engine                        Generate mathematical probabilities
                                      from statistical models

  Grok AI service                     Analyze structured match
                                      information and return
                                      evidence-based assessments

  Decision engine                     Compare model outputs and evaluate
                                      proposed adjustments

  Prediction validator                Enforce probability, data-quality
                                      and market-consistency rules

  Database                            Persist fixtures, features,
                                      forecasts, AI analyses and grading
                                      records

  Performance tracker                 Grade forecasts and evaluate model
                                      performance over time

  Scheduler / worker                  Run automatic fixture analysis,
                                      data refreshes and grading jobs
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 5. Data Architecture

### 5.1 Initial data sources

#### football-data.co.uk

Use for historical football results and the match statistics and odds
fields available in the relevant competition files.

Potential uses:

-   Historical match results.
-   Home and away goals.
-   Match statistics where available.
-   Historical bookmaker odds.
-   Backtesting and baseline comparisons.

Availability and field coverage vary by competition and season. Validate
each dataset before using it.

#### football-data.org

Use for supported football competition information, including:

-   Fixtures.
-   Teams.
-   Competitions.
-   Match results.
-   Match status and scheduling information.

Check API plan restrictions, competition coverage, request limits, and
available fields before relying on it for production data.

#### penaltyblog

Use as a Python modelling library rather than treating it as a data
provider.

Evaluate its suitability for:

-   Poisson models.
-   Dixon-Coles models.
-   Goal probability distributions.
-   Scoreline probability generation.
-   Related football forecasting workflows.

### 5.2 Additional data required

The following information may require additional providers or licensed
datasets:

  -----------------------------------------------------------------------
  Data                                Purpose
  ----------------------------------- -----------------------------------
  Expected goals (xG) and xGA         Team attacking and defensive
                                      strength

  Player statistics                   Player-level performance and
                                      goalscorer probabilities

  Injuries and suspensions            Player availability

  Confirmed lineups                   Starting-player and tactical
                                      information

  Corner statistics                   Corner market predictions

  Referee information                 Match-context features where
                                      predictive value is demonstrated

  Weather                             Environmental context where
                                      relevant

  Current odds                        Market comparison and value
                                      analysis
  -----------------------------------------------------------------------

Do not assume Grok has verified access to live or complete football
information. All material facts used in analysis must be supplied by a
trusted data source or explicitly marked as unverified.

### 5.3 Data processing pipeline

``` text
Data Providers
      |
Data Ingestion
      |
Schema Validation
      |
Entity Normalization
      |
Duplicate Detection
      |
Data Quality Checks
      |
Feature Engineering
      |
Model and AI Services
```

Every data record used for a forecast should retain its source and
relevant timestamps.

------------------------------------------------------------------------

## 6. Prediction Model Engine

The model engine remains responsible for the mathematical probability
foundation.

### 6.1 Models to evaluate

-   Existing PitchProb models.
-   Independent Poisson.
-   Dixon-Coles.
-   Elo ratings.
-   xG-based models, if suitable data is available.
-   Carefully validated model ensembles.

### 6.2 Model outputs

For each eligible match, the model engine should produce structured
results, including:

-   Home-win probability.
-   Draw probability.
-   Away-win probability.
-   Expected home goals.
-   Expected away goals.
-   Scoreline probability distribution.
-   Over/Under probabilities.
-   BTTS probability.
-   Model version.
-   Feature or data version.
-   Prediction timestamp.

The three 1X2 probabilities must be non-negative and sum to 1, subject
only to a documented numerical tolerance.

### 6.3 Market consistency

Where markets are derived from a common scoreline distribution,
calculate them consistently from that distribution.

For example:

-   1X2 probabilities should agree with the scoreline distribution.
-   BTTS probabilities should agree with the probability of both teams
    scoring.
-   Goal-total probabilities should agree with the total-goals
    distribution.
-   Correct-score probabilities should be consistent with the same
    underlying distribution.

Do not create contradictory independent market outputs without a
documented reason.

Corners and player goalscorer markets may require separate statistical
models and dedicated data.

------------------------------------------------------------------------

## 7. Grok AI Intelligence Engine

Grok acts as a contextual analysis and model-review service.

It should receive structured, timestamped information rather than being
asked to predict matches from team names alone.

### 7.1 Core intelligence modules

  -----------------------------------------------------------------------
  Module                              Responsibility
  ----------------------------------- -----------------------------------
  Match Intelligence                  Review match context and available
                                      evidence

  Team Intelligence                   Assess team form, strength and
                                      relevant statistics

  Draw Intelligence                   Investigate conditions associated
                                      with draw probabilities

  Form Intelligence                   Review recent performance using
                                      correctly time-bounded data

  Injury Intelligence                 Assess verified player availability
                                      information

  Lineup Intelligence                 Analyze confirmed lineups when
                                      available

  Tactical Intelligence               Assess relevant tactical
                                      information supported by evidence

  Market Intelligence                 Review market-specific evidence and
                                      data limitations

  Model Review                        Identify disagreements, possible
                                      weaknesses and missing information
  -----------------------------------------------------------------------

These can initially be implemented as logical modules within one
service. Separate autonomous agents are not required for the first
version.

### 7.2 Grok input

A match-analysis request should include:

-   Match and competition identifiers.
-   Home and away teams.
-   Scheduled kickoff time.
-   Forecast cutoff timestamp.
-   Existing model probabilities.
-   Model version.
-   Relevant historical and recent team statistics.
-   Available xG information.
-   Confirmed or reported player availability, with source and
    timestamp.
-   Confirmed lineups, if available.
-   Relevant odds, if available.
-   Data-quality indicators.
-   Missing-information indicators.

### 7.3 Grok output

Require structured JSON containing:

-   Match identifier.
-   Analysis timestamp.
-   Summary of relevant evidence.
-   Key factors supporting the existing model.
-   Key factors challenging the existing model.
-   Draw-related observations.
-   Missing or uncertain information.
-   Suggested probability adjustment, if justified.
-   Explanation for the suggested adjustment.
-   Confidence in the quality of the analysis.
-   Source references supplied with the input.
-   Explicit recommendation: retain, review, or propose adjustment.

Grok must not fabricate source references, injuries, lineups,
statistics, or events.

### 7.4 AI limitations

Grok's language-model confidence is not equivalent to statistical
probability calibration.

Its recommendations must be evaluated against historical outcomes before
being used to change production probabilities.

------------------------------------------------------------------------

## 8. Decision and Probability Validation Engine

This is the control layer between AI analysis and final predictions.

### 8.1 Required behavior

The engine must:

1.  Receive existing model probabilities.
2.  Receive Grok's structured analysis.
3.  Check data completeness and timestamps.
4.  Identify material disagreements.
5.  Evaluate whether the proposed adjustment is supported by validated
    evidence.
6.  Apply only adjustments permitted by the validated combination
    method.
7.  Reject unsupported or malformed recommendations.
8.  Normalize and validate probabilities.
9.  Produce a final prediction or NO PICK classification.
10. Store the original and final forecasts separately.

### 8.2 Model disagreement example

Existing model:

  Outcome     Probability
  --------- -------------
  Home                55%
  Draw                20%
  Away                25%

Grok's contextual assessment:

  Outcome     Suggested Probability
  --------- -----------------------
  Home                          38%
  Draw                          37%
  Away                          25%

The decision engine must not automatically accept Grok's suggested
distribution.

It should investigate:

-   Which evidence caused the disagreement?
-   Is the evidence verified and available before kickoff?
-   Does the AI-assisted method improve historical out-of-sample log
    loss and calibration?
-   Is the adjustment supported by enough comparable historical
    observations?
-   Does the proposed distribution remain coherent with the other
    markets?

If there is insufficient evidence, retain the existing model
probabilities.

### 8.3 Controlled combination methods

Evaluate approaches such as:

-   Weighted probability averaging.
-   Logistic regression stacking.
-   Calibrated meta-models.
-   League-aware models with partial pooling.

Learn combination weights from chronological training data only.

Do not let Grok select arbitrary weights for individual matches.

### 8.4 NO PICK mechanism

The system must support a NO PICK outcome when:

-   Model disagreement is excessive.
-   Data is incomplete or unreliable.
-   Probabilities are poorly calibrated for the relevant market.
-   No validated predictive advantage exists.
-   A required player or corner dataset is unavailable.

Confidence classifications must be based on historical validation, not
arbitrary labels.

------------------------------------------------------------------------

## 9. Prediction Markets

### 9.1 1X2

Use the core scoreline and outcome probability models.

Pay particular attention to draw probability estimation and calibration.

### 9.2 Goals and BTTS

Support:

-   Over/Under 1.5.
-   Over/Under 2.5.
-   Over/Under 3.5.
-   BTTS Yes/No.
-   Correct-score distributions.
-   Double Chance derived from 1X2 probabilities.

### 9.3 Corners

Do not generate corner predictions from goal models alone.

Develop a dedicated corners dataset and evaluate appropriate
count-distribution models, such as Poisson or Negative Binomial
approaches where justified by the data.

Evaluate:

-   Total corners.
-   Home corners.
-   Away corners.
-   Over/Under corner lines.

Do not activate a market until data coverage and out-of-sample
performance are adequate.

### 9.4 Player goalscorer

Require:

-   Player identity and team mapping.
-   Expected minutes or starting probability.
-   Confirmed lineup status when available.
-   Player goal and shot statistics.
-   Penalty-taking information where available.
-   Team expected-goals context.
-   Opponent defensive context.

The system must distinguish between a player being unavailable, not
selected, and having an uncertain status.

Do not produce an anytime goalscorer probability when player identity or
availability data is insufficient.

------------------------------------------------------------------------

## 10. Automated and On-Demand Operation

### 10.1 Automatic workflow

``` text
Scheduled Job
     |
Fetch Upcoming Fixtures
     |
Check Data Availability
     |
Update Match Features
     |
Run Prediction Models
     |
Request Grok Analysis
     |
Run Decision Engine
     |
Validate Final Predictions
     |
Save Immutable Forecast
     |
Publish Eligible Prediction
```

### 10.2 On-demand workflow

``` text
User Selects Match
       |
Next.js Request
       |
FastAPI Endpoint
       |
Retrieve Existing Match Data
       |
Check Data Freshness
       |
Run or Retrieve Model Prediction
       |
Request AI Analysis if Needed
       |
Decision and Validation
       |
Return Analysis and Prediction
```

Use caching to avoid unnecessary API calls and duplicate AI analysis.

A new forecast version should be created when a meaningful new analysis
is generated. Existing forecast records must never be overwritten.

### 10.3 Scheduling and background jobs

Use a background-job mechanism appropriate to the deployment
environment.

The scheduler should support:

-   Fixture synchronization.
-   Data refreshes.
-   Pre-match prediction generation.
-   AI analysis.
-   Lineup refreshes.
-   Post-match grading.
-   Model monitoring.

Do not rely on an HTTP request remaining open while lengthy analysis
runs.

------------------------------------------------------------------------

## 11. Database Design

SQLite can be used during early development. Design the schema so it can
migrate to PostgreSQL.

Recommended logical entities:

  Table                Purpose
  -------------------- ------------------------------------------
  competitions         Supported competitions
  teams                Normalized team records
  players              Normalized player records
  matches              Fixtures and match results
  data_sources         Data provider metadata
  match_features       Timestamped pre-match features
  model_predictions    Individual model outputs
  ai_analyses          Grok analysis records
  forecast_snapshots   Immutable published forecast versions
  forecast_markets     Market-specific forecast probabilities
  forecast_grades      Actual outcomes and grading records
  model_versions       Model configuration and version metadata
  model_evaluations    Historical evaluation metrics
  api_usage            AI and external API usage monitoring

### 11.1 Immutable forecast records

Every forecast snapshot should include:

-   Unique forecast ID.
-   Match ID.
-   Competition.
-   Home team.
-   Away team.
-   Forecast creation timestamp.
-   Scheduled kickoff timestamp.
-   Model version.
-   Feature/data version.
-   Original model probabilities.
-   AI-assisted probabilities, if applicable.
-   Final validated probabilities.
-   Confidence classification.
-   NO PICK status where applicable.
-   AI analysis reference.
-   Forecast status.

Historical grading must use the eligible forecast created before kickoff
according to a clearly defined selection policy.

Never grade against a mutable current-predictions table.

### 11.2 Separate grading records

Store actual results and grading information separately.

Include:

-   Forecast ID.
-   Match completion status.
-   Actual home goals.
-   Actual away goals.
-   Actual outcome.
-   Market outcomes.
-   Grading timestamp.
-   Grading status.

------------------------------------------------------------------------

## 12. Evaluation and Continuous Improvement

The system must evaluate the existing model, Grok-assisted model, and
combined model independently.

### 12.1 Validation methodology

Use chronological walk-forward validation.

For each evaluation window:

1.  Train using historical data.
2.  Fit calibration and ensemble weights using permitted historical
    observations.
3.  Generate predictions for future matches.
4.  Preserve the forecasts.
5.  Grade them after matches finish.
6.  Advance the evaluation window.
7.  Repeat.

Prevent future information from entering features, calibration, model
selection, or ensemble training.

### 12.2 Evaluation metrics

Track:

-   Accuracy.
-   Multiclass log loss.
-   Brier score.
-   Ranked Probability Score (RPS).
-   Expected Calibration Error (ECE).
-   Wilson confidence intervals.
-   Precision and recall where relevant.
-   Prediction coverage.
-   NO PICK percentage.
-   ROI and yield only when realistic historical odds are available and
    bookmaker margins are considered.

### 12.3 Evaluation breakdowns

Report performance by:

-   Competition.
-   Season.
-   Market.
-   Confidence band.
-   Home, draw and away outcomes.
-   Model version.
-   Forecast timing.
-   AI-assisted versus non-AI-assisted predictions.

### 12.4 Model champion/challenger process

Maintain a validated production **champion** model.

New model versions and AI-assisted combinations act as **challengers**.

Promote a challenger only when it demonstrates credible out-of-sample
improvement against the champion using the same evaluation periods and
appropriate statistical comparisons.

Do not automatically replace a model because it performs better on a
small sample.

------------------------------------------------------------------------

## 13. API Design

Initial FastAPI endpoint candidates:

  -------------------------------------------------------------------------------
  Method                  Endpoint                        Purpose
  ----------------------- ------------------------------- -----------------------
  GET                     `/api/fixtures`                 Retrieve upcoming
                                                          fixtures

  GET                     `/api/matches/{match_id}`       Retrieve match details

  GET                     `/api/predictions/{match_id}`   Retrieve validated
                                                          prediction

  POST                    `/api/ai/analyze/{match_id}`    Request on-demand AI
                                                          analysis

  GET                     `/api/ai/analysis/{match_id}`   Retrieve AI analysis

  GET                     `/api/competitions`             Retrieve supported
                                                          competitions

  GET                     `/api/model/performance`        Retrieve model
                                                          performance

  GET                     `/api/model/comparison`         Compare prediction
                                                          systems

  GET                     `/api/markets/{match_id}`       Retrieve available
                                                          market predictions
  -------------------------------------------------------------------------------

Endpoint names and request/response schemas should be finalized after
auditing the existing API to avoid breaking current integrations.

Protect endpoints with suitable authentication, authorization, rate
limiting, and input validation.

------------------------------------------------------------------------

## 14. Frontend Integration

Add an AI analysis experience to the existing Next.js application.

### 14.1 Suggested features

-   AI Match Analysis.
-   AI Predictions.
-   Model Comparison.
-   Confidence Assessment.
-   Draw Analysis.
-   Market Predictions.
-   Historical AI Performance.
-   Model Performance Dashboard.

### 14.2 Match analysis display

A match page should distinguish:

1.  Existing mathematical model prediction.
2.  Grok analysis and evidence.
3.  AI-assisted model prediction, if validated.
4.  Final approved prediction.
5.  Confidence and data-quality indicators.
6.  NO PICK status, where applicable.

Show the analysis timestamp and model version so users can understand
when and how the forecast was produced.

Do not present AI-generated explanations as verified facts unless their
supporting data has been verified.

------------------------------------------------------------------------

## 15. Security, Reliability and Cost Controls

### Security

-   Keep API keys server-side.
-   Use environment secrets.
-   Validate all external API responses.
-   Sanitize user input.
-   Restrict administrative model-management endpoints.
-   Apply authentication and authorization.
-   Log errors without exposing secrets.

### Reliability

-   Add timeouts and controlled retries.
-   Handle unavailable data providers.
-   Prevent duplicate scheduled jobs.
-   Make background tasks idempotent where possible.
-   Record provider failures and stale data.
-   Do not publish a market prediction when its required data is
    missing.

### Cost management

-   Cache repeated match analyses.
-   Avoid sending the same unchanged match context to Grok repeatedly.
-   Use structured, compact inputs.
-   Analyze only eligible fixtures.
-   Track token usage and API cost.
-   Set configurable daily and monthly spending limits.
-   Reserve more expensive analysis for cases where it has demonstrated
    value.

------------------------------------------------------------------------

## 16. Implementation Roadmap

  -----------------------------------------------------------------------
  Phase                   Work                    Expected deliverable
  ----------------------- ----------------------- -----------------------
  1\. Repository audit    Inspect project         Existing architecture
                          structure, models, data report
                          pipelines, API,         
                          database and hosting    

  2\. Grok integration    Configure xAI API       Working Grok service
                          access and structured   
                          responses               

  3\. AI intelligence     Build match, team,      AI analysis service
                          draw, form and          
                          model-review modules    

  4\. Model integration   Connect existing models Unified model interface
                          and evaluate            
                          `penaltyblog`           
                          approaches              

  5\. Decision engine     Implement controlled    Validated prediction
                          combination, validation pipeline
                          and NO PICK logic       

  6\. Evaluation          Add immutable           Performance monitoring
                          snapshots, grading and  
                          walk-forward            
                          comparisons             

  7\. Frontend            Add AI analysis and     Integrated PitchProb AI
                          prediction experiences  interface
                          to Next.js              

  8\. Production          Add security,           Production-ready system
  hardening               scheduling, monitoring  
                          and deployment          
                          improvements            
  -----------------------------------------------------------------------

Implementation must proceed incrementally. Audit the existing repository
before creating files or changing the current prediction architecture.

------------------------------------------------------------------------

## 17. Acceptance Criteria

The system is ready for controlled production evaluation when:

1.  Grok API requests work securely from the backend.
2.  Automatic and on-demand analysis both work.
3.  All six competitions can be represented using normalized competition
    identifiers.
4.  Existing prediction models remain operational.
5.  AI analysis uses timestamped, structured data.
6.  AI recommendations cannot bypass the decision engine.
7.  Final probabilities pass mathematical validation.
8.  Unsupported markets are disabled rather than fabricated.
9.  Forecast snapshots are immutable.
10. Historical grading uses eligible pre-kickoff forecasts.
11. Walk-forward evaluation compares existing and AI-assisted models
    fairly.
12. The frontend clearly distinguishes model predictions and AI
    analysis.
13. API usage and operational failures are monitored.
14. No claimed improvement is reported without supporting evaluation
    results.

------------------------------------------------------------------------

## 18. Key Technical Decisions

  -----------------------------------------------------------------------
  Area                                Decision
  ----------------------------------- -----------------------------------
  AI architecture                     Hybrid autonomous and on-demand
                                      agent

  AI provider                         xAI Grok API

  AI authority                        Analysis and recommendations, not
                                      unrestricted probability control

  Final prediction authority          Validated mathematical decision
                                      engine

  Model integration                   Existing models plus evaluated
                                      Poisson, Dixon-Coles and Elo
                                      approaches

  Competitions                        Five major European domestic
                                      leagues plus UEFA Champions League

  Markets                             1X2, goals, BTTS, correct score,
                                      double chance, corners and player
                                      goalscorer

  Backend                             Python / FastAPI

  Frontend                            Next.js

  Initial database                    SQLite

  Future database                     PostgreSQL

  Modelling library                   `penaltyblog`

  Historical evaluation               Chronological walk-forward
                                      validation

  Forecast history                    Immutable snapshots

  Deployment target                   Vercel frontend and separately
                                      deployed FastAPI backend, subject
                                      to repository and hosting audit
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 19. Final Development Principle

PitchProb AI must be treated as a quantitative forecasting system, not
an AI-generated betting tip service.

The statistical models provide the probability foundation. Grok
contributes contextual analysis and identifies evidence that may
challenge existing predictions. The decision engine determines whether
any proposed adjustment is supported by validated evidence. The
evaluation pipeline measures whether the resulting system genuinely
performs better.

The goal is not to maximize apparent accuracy or confidence.

The goal is to produce more reliable, calibrated, transparent and
statistically defensible football predictions on unseen future matches.

**First implementation action:** Audit the existing PitchProb
repository, identify its current architecture and dependencies, inspect
the prediction and tracking pipelines, and produce an integration plan
before modifying the codebase.
