import Link from "next/link";
import { ChevronDown, Crosshair } from "lucide-react";
import AppHeader from "@/components/AppHeader";
import ProbabilityBar from "@/components/ProbabilityBar";
import TeamBadge from "@/components/TeamBadge";
import { getWeeklySlate } from "@/lib/api";
import styles from "@/components/ui.module.css";
import type { Outcome } from "@/lib/types";

const outcomeNames: Record<Outcome, string> = { H: "Home win", D: "Draw", A: "Away win" };

function kickoffLabel(value: string) {
  return new Intl.DateTimeFormat("en-GB", {
    weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
    timeZone: "UTC", hourCycle: "h23",
  }).format(new Date(value)) + " UTC";
}

function percent(value: number, digits = 0) {
  return new Intl.NumberFormat("en", {
    style: "percent", maximumFractionDigits: digits,
  }).format(value);
}

export default async function WeeklySlatePage() {
  const weekly = await getWeeklySlate();
  const resultSlate = weekly.result_slate;
  const scoreSlate = weekly.correct_score_slate;
  const hasForecasts = resultSlate.picks.length > 0 || scoreSlate.picks.length > 0;

  return (
    <div className={styles.pageGrid}>
      <AppHeader />
      <header className={styles.weeklyHeading}>
        <div>
          <h1 className={styles.pageTitle}>This week</h1>
          <p className={styles.weeklyIntro}>
            {new Intl.DateTimeFormat("en-GB", {
              day: "numeric", month: "short", timeZone: "UTC",
            }).format(new Date(`${weekly.week_start}T00:00:00Z`))}
            {" – "}
            {new Intl.DateTimeFormat("en-GB", {
              day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
            }).format(new Date(`${weekly.week_end}T00:00:00Z`))}
            {" · Times in UTC"}
          </p>
        </div>
      </header>

      {!hasForecasts ? (
        <div className={styles.empty}>
          <strong>No upcoming forecasts available this week.</strong>
          <span>The weekly view will populate when fixtures and predictions are in the database.</span>
        </div>
      ) : (
        <>
          <section aria-label="Weekly result summary" className={styles.weeklyMetrics}>
            <article className={styles.weeklyMetric}>
              <span>Expected correct results</span>
              <strong>{resultSlate.n ? `${resultSlate.expected_correct.toFixed(1)} of ${resultSlate.n}` : "—"}</strong>
            </article>
            <article className={styles.weeklyMetric}>
              <span>Chance all selected results are correct</span>
              <strong>{resultSlate.n ? percent(resultSlate.chance_all_correct, 2) : "—"}</strong>
            </article>
          </section>

          <section className={styles.weeklySection} aria-labelledby="weekly-results-title">
            <div className={styles.weeklySectionHeading}>
              <h2 id="weekly-results-title">Selected match forecasts</h2>
              <span>{resultSlate.n} of 13 matches</span>
            </div>
            <p className={styles.weeklySectionNote}>
              Highest-probability 1X2 selections from the Premier League, La Liga, Serie A and Bundesliga.
            </p>
            {resultSlate.picks.length ? (
              <div className={styles.weeklyList}>
                {resultSlate.picks.map((pick) => (
                  <details className={styles.weeklyMatch} key={pick.id}>
                    <summary className={styles.weeklyMatchSummary}>
                      <span className={styles.weeklyCardMeta}>
                        {pick.league_emblem_url && <img src={pick.league_emblem_url} alt="" />}
                        <span>{pick.league_name}</span>
                        <small>{kickoffLabel(pick.kickoff_utc)}</small>
                      </span>
                      <span className={styles.weeklyMatchup}>
                        <span className={styles.weeklyTeam}>
                          <TeamBadge name={pick.home} crest={null} />
                          <strong>{pick.home}</strong>
                        </span>
                        <span className={styles.weeklyPrediction}>
                          <strong>{pick.label}</strong>
                          <small>{percent(pick.p)}</small>
                        </span>
                        <span className={styles.weeklyTeam}>
                          <TeamBadge name={pick.away} crest={null} />
                          <strong>{pick.away}</strong>
                        </span>
                      </span>
                      <ChevronDown className={styles.weeklyExpandIcon} aria-hidden="true" />
                    </summary>
                    <div className={styles.weeklyMatchDetails}>
                      <p>Selected prediction: <strong>{outcomeNames[pick.event]} · {percent(pick.p)}</strong></p>
                      <ProbabilityBar
                        forecast={{
                          p_home: pick.probs.H,
                          p_draw: pick.probs.D,
                          p_away: pick.probs.A,
                          pick: pick.event,
                        }}
                      />
                      <Link className={styles.textLink} href={`/match/${pick.id}`}>
                        Open match details
                      </Link>
                    </div>
                  </details>
                ))}
              </div>
            ) : (
              <p className={styles.empty}>No upcoming result forecasts for the selected leagues.</p>
            )}
          </section>

          <section className={styles.weeklySection} aria-labelledby="weekly-scores-title">
            <div className={styles.weeklySectionHeading}>
              <div className={styles.weeklyScoreTitle}>
                <Crosshair aria-hidden="true" />
                <h2 id="weekly-scores-title">Correct-score forecasts</h2>
              </div>
              <span>Up to 4 matches</span>
            </div>
            <p className={styles.weeklySectionNote}>
              Exact scores are low-probability outcomes. These are the most likely scorelines in the available fixtures.
            </p>
            {scoreSlate.picks.length ? (
              <div className={styles.weeklyScoreGrid}>
                {scoreSlate.picks.map((pick) => (
                  <article className={styles.weeklyScoreCard} key={pick.id}>
                    <div className={styles.weeklyScoreMeta}>
                      <span className={styles.weeklyScoreLeague}>
                        {pick.league_emblem_url && <img src={pick.league_emblem_url} alt="" />}
                        {pick.league_name}
                      </span>
                      <time dateTime={pick.kickoff_utc}>{kickoffLabel(pick.kickoff_utc)}</time>
                      <span className={styles.weeklyScoreProbability}>
                        <small>Probability</small>
                        <strong>{percent(pick.p, 1)}</strong>
                      </span>
                    </div>
                    <div className={styles.weeklyScoreMatch}>
                      <span className={styles.weeklyScoreTeam}>
                        <TeamBadge name={pick.home} crest={null} />
                        <strong>{pick.home}</strong>
                      </span>
                      <strong className={styles.weeklyScore}>{pick.score}</strong>
                      <span className={styles.weeklyScoreTeam}>
                        <TeamBadge name={pick.away} crest={null} />
                        <strong>{pick.away}</strong>
                      </span>
                    </div>
                    {pick.alternatives.length > 0 && (
                      <p className={styles.weeklyAlternatives}>
                        Alternatives: {pick.alternatives.map(([score, probability]) =>
                          `${score} (${percent(probability, 1)})`,
                        ).join(" · ")}
                      </p>
                    )}
                    <Link className={styles.weeklyScoreLink} href={`/match/${pick.id}`}>
                      Match details
                    </Link>
                  </article>
                ))}
              </div>
            ) : (
              <p className={styles.empty}>Correct-score forecasts are not available for this week.</p>
            )}
          </section>
          <p className={styles.weeklyDisclaimer}>Forecasts are statistical estimates, not betting advice. 18+ only.</p>
        </>
      )}
    </div>
  );
}
