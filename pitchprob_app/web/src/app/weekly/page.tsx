import Link from "next/link";
import { BarChart3, CheckCircle2, Crosshair } from "lucide-react";
import AppHeader from "@/components/AppHeader";
import TeamBadge from "@/components/TeamBadge";
import WeeklyForecastTable from "@/components/WeeklyForecastTable";
import { getWeeklySlate } from "@/lib/api";
import styles from "@/components/ui.module.css";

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
  const weekLabel = `${new Intl.DateTimeFormat("en-GB", {
    day: "numeric", month: "short", timeZone: "UTC",
  }).format(new Date(`${weekly.week_start}T00:00:00Z`))} – ${new Intl.DateTimeFormat("en-GB", {
    day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
  }).format(new Date(`${weekly.week_end}T00:00:00Z`))}`;

  return (
    <div className={styles.pageGrid}>
      <AppHeader />
      <header className={styles.weeklyHeading}>
        <div className={styles.weeklyHeadingCopy}>
          <h1 className={styles.weeklyTitle}>Selected match forecasts</h1>
          <p className={styles.weeklyIntro}>
            Highest-probability 1X2 selections from the Premier League, La Liga, Serie A and Bundesliga.
          </p>
          <p className={styles.weeklyDateRange}>{weekLabel} · Times in UTC</p>
        </div>
        <section className={styles.weeklyMetrics} aria-label="Weekly result summary">
          <article className={styles.weeklyMetric}>
            <span className={styles.weeklyMetricIcon}><CheckCircle2 aria-hidden="true" /></span>
            <span>Expected correct results</span>
            <strong>{resultSlate.n ? `${resultSlate.expected_correct.toFixed(1)} of ${resultSlate.n}` : "—"}</strong>
          </article>
          <article className={styles.weeklyMetric}>
            <span className={styles.weeklyMetricIcon}><BarChart3 aria-hidden="true" /></span>
            <span>Chance all selected results are correct</span>
            <strong>{resultSlate.n ? percent(resultSlate.chance_all_correct, 2) : "—"}</strong>
          </article>
        </section>
      </header>

      <section className={styles.weeklySection} aria-label="Selected match forecasts">
        <div className={styles.weeklyTableHeading}>
          <span>{resultSlate.n} of 13 matches</span>
        </div>
        {resultSlate.picks.length
          ? <WeeklyForecastTable picks={resultSlate.picks} />
          : <p className={styles.empty}>No upcoming result forecasts are available this week.</p>}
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
                    <TeamBadge name={pick.home} crest={pick.home_crest} />
                    <strong>{pick.home}</strong>
                  </span>
                  <strong className={styles.weeklyScore}>{pick.score}</strong>
                  <span className={styles.weeklyScoreTeam}>
                    <TeamBadge name={pick.away} crest={pick.away_crest} />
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
    </div>
  );
}
