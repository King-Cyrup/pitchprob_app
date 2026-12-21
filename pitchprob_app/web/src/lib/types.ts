export type Outcome = "H" | "D" | "A";

export type Forecast = {
  p_home: number;
  p_draw: number;
  p_away: number;
  p_over25: number;
  p_btts: number;
  over15: number | null;
  exp_total: number | null;
  xg_home: number | null;
  xg_away: number | null;
  model?: string;
  pick: Outcome;
  pick_prob: number;
  lead_points?: number;
  trained_through?: string | null;
};

export type MatchResult = {
  home_goals: number;
  away_goals: number;
  outcome: Outcome;
};

export type Match = {
  id: number;
  league: string;
  league_name: string;
  league_emblem_url: string | null;
  kickoff_utc: string;
  status: string;
  matchday: number | null;
  home: string;
  away: string;
  home_crest: string | null;
  away_crest: string | null;
  forecast: Forecast | null;
  result: MatchResult | null;
  pick_hit: boolean | null;
  flags: Array<{ side: string; type: string; days: number }>;
  note: string | null;
  updated_at: string;
};

export type ValidationStatus = "validated" | "experimental" | "unavailable";

export type MarketValidation = {
  n: number;
  model_loss: number | null;
  baseline_loss: number | null;
  status: ValidationStatus;
};

export type SeasonCornerAverage = {
  matches: number;
  corners_for: number | null;
  corners_against: number | null;
  total_per_match: number | null;
};

export type SeasonCornerAverages = {
  home_team: SeasonCornerAverage | null;
  away_team: SeasonCornerAverage | null;
};

export type CornerH2H = {
  meetings: number;
  corners_for_home_team: number | null;
  corners_for_away_team: number | null;
  total_per_match: number | null;
  list: Array<{ date: string; home: string; away: string; corners: string }>;
};

export type Corners = {
  available: boolean;
  reason?: string;
  expected?: { home: number; away: number; total: number };
  total_over?: Record<string, number>;
  team_over?: {
    home: Record<string, number>;
    away: Record<string, number>;
  };
  season_average?: SeasonCornerAverages | null;
  h2h?: CornerH2H | null;
  validation?: MarketValidation | null;
};

export type CorrectScore = {
  top: Array<{ score: string; p: number }>;
  grid: number[][];
  grid_note: string;
  grid_other: number | null;
};

export type MatchContext = {
  form_home: string[];
  form_away: string[];
  h2h: Array<{
    date: string;
    season: string;
    home: string;
    away: string;
    score: string;
    home_goals: number;
    away_goals: number;
    fixture_outcome: Outcome;
  }>;
  season_ppg_home: number | null;
  season_ppg_away: number | null;
  league_gpm: number | null;
  avg_goals_home: number | null;
  avg_goals_away: number | null;
};

export type AiProbabilities = Record<Outcome, number> | null;

/** One completed Grok analysis, as returned inside GET /api/matches/{id}. */
export type AiAnalysis = {
  analysis_id: string;
  created_at: string;
  evidence_summary?: string | null;
  supporting_factors?: string[];
  challenging_factors?: string[];
  draw_observations?: string | null;
  missing_or_uncertain?: string[];
  suggested_adjustment?: AiProbabilities;
  adjustment_explanation?: string | null;
  analysis_confidence?: string | null;
  recommendation?: "retain" | "review" | "propose_adjustment" | (string & {});
};

/** The decision-engine verdict exposed by GET /api/matches/{id}. */
export type AiDecision = {
  original_probabilities: AiProbabilities;
  ai_probabilities: AiProbabilities;
  final_probabilities: AiProbabilities;
  no_pick: boolean;
  pick: Outcome | null;
  recommendation?: string | null;
  ai_analysis_id?: string | null;
};

/** The shape returned by GET /api/matches/{id}. */
export type MatchDetails = {
  id: number;
  competition: {
    code: string;
    name: string;
    country: string;
    season: string;
    stage: string | null;
    emblem_url: string | null;
    kind: string;
  };
  kickoff_utc: string;
  home: { name: string; badge_url: string | null };
  away: { name: string; badge_url: string | null };
  neutral: boolean;
  forecast: Forecast | null;
  goals: {
    exp_home: number | null;
    exp_away: number | null;
    exp_total: number | null;
    over: Record<string, number>;
    btts: number | null;
  };
  correct_score: CorrectScore;
  corners: Corners;
  validation: Record<string, MarketValidation | null>;
  flags: Array<{ side: string; type: string; days: number }>;
  result: MatchResult | null;
  context: MatchContext;
  ai_analysis: AiAnalysis | null;
  decision: AiDecision;
  note: string | null;
};

export type MatchesResponse = {
  date: string;
  matches: Match[];
  leagues: Array<{ code: string; name: string; emblem_url: string | null }>;
};

export type DateAvailability = {
  date: string;
  total: number;
  by_competition: Record<string, number>;
};

export type WeeklyHeadToHead = {
  meetings: number;
  home_wins: number;
  draws: number;
  away_wins: number;
};

export type WeeklySlateResponse = {
  week_start: string;
  week_end: string;
  result_slate: {
    n: number;
    expected_correct: number;
    chance_all_correct: number;
    picks: Array<{
      id: number;
      league: string;
      league_name: string;
      league_emblem_url: string | null;
      kickoff_utc: string;
      home: string;
      away: string;
      home_crest: string | null;
      away_crest: string | null;
      h2h: WeeklyHeadToHead;
      event: Outcome;
      label: string;
      p: number;
      probs: Record<Outcome, number>;
    }>;
  };
  correct_score_slate: {
    expected_correct: number;
    chance_all_correct: number;
    picks: Array<{
      id: number;
      league: string;
      league_name: string;
      league_emblem_url: string | null;
      kickoff_utc: string;
      home: string;
      away: string;
      home_crest: string | null;
      away_crest: string | null;
      h2h: WeeklyHeadToHead;
      score: string;
      p: number;
      alternatives: Array<[string, number]>;
    }>;
  };
};

export type ResultsDaysResponse = Array<{ date: string; n: number; hits: number }>;

export type ResultsResponse = {
  date: string;
  summary: { n: number; hits: number; accuracy: number | null };
  leagues: Array<{
    code: string;
    name: string;
    emblem_url: string | null;
    matches: Match[];
  }>;
};

export type TeamSeasonMatchesResponse = {
  season: string;
  competition: {
    code: string;
    name: string;
    country: string;
    emblem_url: string | null;
  };
  team: { name: string; crest_url: string | null };
  matches: Array<{
    date: string;
    home: string;
    away: string;
    home_goals: number;
    away_goals: number;
    home_crest: string | null;
    away_crest: string | null;
  }>;
};

export type InsightsResponse = {
  source: "live" | "backtest";
  available: boolean;
  n: number;
  note?: string;
  confidence: Array<{ from: number; to: number; n: number; confidence: number; hit_rate: number }>;
  thresholds: Array<{ from: number; to: number; n: number; hit_rate: number }>;
  calibration: Array<{ from: number; to: number; n: number; confidence: number; hit_rate: number }>;
  spread_calibration: Array<{ from: number; to: number; n: number; confidence: number; hit_rate: number; range?: string }>;
  comparison: Array<{ model: string; n: number; logloss: number; pick_rate: number | null }>;
  leagues: Array<{ league: string; league_name: string; n: number; goals_per_match: number }>;
  tracker?: {
    n: number;
    snapshots: number;
    pattern_status: string;
    market_status: Array<{ market: string; n: number; avg_logloss?: number; status: string }>;
    patterns: Array<{ type: string; band: string; n: number; observation: string; interval: [number, number] }>;
  };
};
