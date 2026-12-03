import Link from "next/link";
import AppHeader from "@/components/AppHeader";
import ResultMatchRow from "@/components/ResultMatchRow";
import type { ResultsDaysResponse } from "@/lib/types";
import { getResults, getResultsDays } from "@/lib/api";
import styles from "@/components/ui.module.css";

type TrendPoint = { date: string; accuracy: number };

export default async function ResultsPage({
  searchParams,
}: {
  searchParams: Promise<{ date?: string; period?: string }>;
}) {
  const query = await searchParams;
  const days = await getResultsDays();
  const periods = [7, 30, 90] as const;
  const period = periods.find((value) => String(value) === query.period) ?? 30;
  const today = new Date().toISOString().slice(0, 10);
  const selectedDate = days.some((day) => day.date === query.date)
    ? query.date!
    : days[0]?.date || today;
  const selectedResults = days.length ? await getResults(selectedDate) : null;

  const rangeStart = new Date(`${today}T00:00:00Z`);
  rangeStart.setUTCDate(rangeStart.getUTCDate() - period + 1);
  const rangeStartIso = rangeStart.toISOString().slice(0, 10);
  const previousStart = new Date(rangeStart);
  previousStart.setUTCDate(previousStart.getUTCDate() - period);
  const previousStartIso = previousStart.toISOString().slice(0, 10);
  const currentDays = days
    .filter((day) => day.date >= rangeStartIso && day.date <= today)
    .sort((a, b) => a.date.localeCompare(b.date));
  const previousDays = days.filter((day) => day.date >= previousStartIso && day.date < rangeStartIso);
  const current = summarize(currentDays);
  const previous = summarize(previousDays);
  const change = previous.n ? (current.hits / Math.max(current.n, 1) - previous.hits / previous.n) * 100 : null;
  const trend = cumulativeTrend(currentDays);
  const accuracy = current.n ? current.hits / current.n : 0;

  return (
    <div className={`${styles.pageGrid} ${styles.resultsPage}`}>
      <AppHeader />
      <header className={styles.resultsHeading}>
        <div className={styles.resultsTitleGroup}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M4 20V12h4v8H4Zm6 0V5h4v15h-4Zm6 0V9h4v11h-4Z" />
          </svg>
          <div>
            <h1 className={styles.resultsTitle}>Results</h1>
            <p>Match results and prediction performance.</p>
          </div>
        </div>
        <details className={styles.resultsPeriod}>
          <summary>
            Last {period} Days
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m7 10 5 5 5-5" /></svg>
          </summary>
          <div className={styles.resultsPeriodMenu}>
            {periods.map((option) => (
              <Link
                key={option}
                href={`/results?period=${option}&date=${selectedDate}`}
                aria-current={option === period ? "true" : undefined}
              >
                Last {option} Days
              </Link>
            ))}
          </div>
        </details>
      </header>

      <section className={styles.resultsKpis} aria-label={`Results from the last ${period} days`}>
        <article className={styles.resultsKpi}>
          <svg className={styles.resultsKpiTrophy} viewBox="0 0 24 24" aria-hidden="true">
            <path d="M7 3h10v3h4v3a5 5 0 0 1-5 5h-.3A5 5 0 0 1 13 16v2h4v3H7v-3h4v-2a5 5 0 0 1-2.7-2H8a5 5 0 0 1-5-5V6h4V3Zm0 5H5v1a3 3 0 0 0 2.2 2.9A8 8 0 0 1 7 9V8Zm10 0v1a8 8 0 0 1-.2 2.9A3 3 0 0 0 19 9V8h-2Z" />
          </svg>
          <div>
            <strong>{current.n ? `${(accuracy * 100).toFixed(1)}%` : "—"}</strong>
            <span>Accuracy</span>
            {change !== null && (
              <small className={change >= 0 ? styles.resultsPositive : styles.resultsNegative}>
                {change >= 0 ? "↑ +" : "↓ "}{Math.abs(change).toFixed(1)}% vs previous
              </small>
            )}
          </div>
        </article>
        <article className={styles.resultsKpi}>
          <svg className={styles.resultsKpiHit} viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="12" cy="12" r="10" /><path d="m7 12 3.2 3.2L17.5 8" />
          </svg>
          <div><strong>{current.hits}</strong><span>Correct Picks</span></div>
        </article>
        <article className={styles.resultsKpi}>
          <svg className={styles.resultsKpiMiss} viewBox="0 0 24 24" aria-hidden="true">
            <path d="m6 6 12 12M18 6 6 18" />
          </svg>
          <div><strong>{current.n - current.hits}</strong><span>Wrong Picks</span></div>
        </article>
        <article className={styles.resultsKpi}>
          <svg className={styles.resultsKpiTrend} viewBox="0 0 24 24" aria-hidden="true">
            <path d="M3 19V5m0 14h18M6 15l4-5 4 3 5-7m-4 0h4v4" />
          </svg>
          <div><strong>{current.n}</strong><span>Total Matches</span></div>
        </article>
      </section>

      <section className={styles.resultsCharts} aria-label="Prediction performance charts">
        <article className={styles.resultsChartPanel}>
          <div className={styles.resultsChartHeading}>
            <h2>Performance Trend</h2>
            <div className={styles.resultsLegend}>
              <span><i className={styles.resultsLegendDot} />Accuracy</span>
              <span><i className={styles.resultsLegendTarget} />Target (60%)</span>
            </div>
          </div>
          <PerformanceTrend data={trend} />
        </article>
        <article className={styles.resultsChartPanel}>
          <h2 className={styles.resultsChartTitle}>Prediction Breakdown</h2>
          {current.n ? (
            <div className={styles.resultsBreakdown}>
              <div
                className={styles.resultsDonut}
                style={{ background: `conic-gradient(var(--hit) ${accuracy * 100}%, var(--miss) 0)` }}
                role="img"
                aria-label={`${current.hits} correct picks and ${current.n - current.hits} incorrect picks`}
              >
                <span><strong>{(accuracy * 100).toFixed(1)}%</strong><small>Accuracy</small></span>
              </div>
              <div className={styles.resultsBreakdownLegend}>
                <div><i className={styles.resultsLegendDot} /><span>Correct<strong>{(accuracy * 100).toFixed(1)}%</strong></span></div>
                <div><i className={styles.resultsLegendMiss} /><span>Incorrect<strong>{((1 - accuracy) * 100).toFixed(1)}%</strong></span></div>
              </div>
            </div>
          ) : <p className={styles.muted}>No graded matches in this period.</p>}
        </article>
      </section>

      <section className={styles.resultsMatchSection}>
        <div className={styles.resultsMatchHeading}>
          <h2>Match results</h2>
          <span>{formatDate(selectedDate)}</span>
        </div>
        {days.length > 0 && (
          <nav className={styles.selectDate} aria-label="Choose a results day">
            {days.map((day) => (
              <Link
                key={day.date}
                className={`${styles.smallChip} ${selectedDate === day.date ? styles.smallChipActive : ""}`}
                href={`/results?period=${period}&date=${day.date}`}
                aria-current={selectedDate === day.date ? "date" : undefined}
              >
                {formatDate(day.date)} · {day.n}
              </Link>
            ))}
          </nav>
        )}
        {selectedResults?.summary.n ? (
          selectedResults.leagues.map((league) => (
            <section className={styles.resultLeague} key={league.code} aria-labelledby={`results-${league.code}`}>
              <h3 className={styles.resultLeagueHeading} id={`results-${league.code}`}>
                {league.emblem_url && <img src={league.emblem_url} alt="" />}
                <span>{league.name}</span>
                <span className={styles.leagueCount}>{league.matches.length}</span>
              </h3>
              <div>{league.matches.map((match) => <ResultMatchRow key={match.id} match={match} />)}</div>
            </section>
          ))
        ) : <p className={styles.muted}>No graded matches for this day.</p>}
      </section>
      <footer className={styles.footer}>Forecasts are statistical estimates, not betting advice. 18+ only.</footer>
    </div>
  );
}

function summarize(days: ResultsDaysResponse) {
  return days.reduce((total, day) => ({ n: total.n + day.n, hits: total.hits + day.hits }), { n: 0, hits: 0 });
}

function cumulativeTrend(days: ResultsDaysResponse): TrendPoint[] {
  let matches = 0;
  let hits = 0;
  return days.map((day) => {
    matches += day.n;
    hits += day.hits;
    return { date: day.date, accuracy: matches ? hits / matches : 0 };
  });
}

function PerformanceTrend({ data }: { data: TrendPoint[] }) {
  if (!data.length) return <p className={styles.muted}>No graded matches in this period.</p>;

  const width = 700;
  const height = 270;
  const left = 48;
  const right = 684;
  const top = 24;
  const bottom = 220;
  const plotHeight = bottom - top;
  const points = data.map((point, index) => {
    const x = data.length === 1 ? (left + right) / 2 : left + (index / (data.length - 1)) * (right - left);
    return { ...point, x, y: bottom - point.accuracy * plotHeight };
  });
  const line = points.map((point, index) => `${index ? "L" : "M"}${point.x},${point.y}`).join(" ");
  const area = `${line} L${points[points.length - 1].x},${bottom} L${points[0].x},${bottom} Z`;
  const tickIndexes = [...new Set([0, Math.round((data.length - 1) / 3), Math.round((data.length - 1) * 2 / 3), data.length - 1])];
  const targetY = bottom - 0.6 * plotHeight;

  return (
    <svg className={styles.resultsTrendSvg} viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Cumulative pick accuracy over time">
      <defs><linearGradient id="trend-fill" x1="0" x2="0" y1="0" y2="1">
        <stop offset="0%" stopColor="var(--hit)" stopOpacity=".22" />
        <stop offset="100%" stopColor="var(--hit)" stopOpacity="0" />
      </linearGradient></defs>
      {[0, 0.25, 0.5, 0.75, 1].map((value) => {
        const y = bottom - value * plotHeight;
        return (
          <g key={value}>
            <line className={styles.resultsTrendGrid} x1={left} x2={right} y1={y} y2={y} />
            <text className={styles.resultsTrendLabel} x={left - 8} y={y + 4} textAnchor="end">{Math.round(value * 100)}%</text>
          </g>
        );
      })}
      <line className={styles.resultsTargetLine} x1={left} x2={right} y1={targetY} y2={targetY} />
      <path d={area} fill="url(#trend-fill)" />
      <path className={styles.resultsTrendLine} d={line} />
      {points.map((point, index) => (
        <circle key={`${point.date}-${index}`} className={styles.resultsTrendPoint} cx={point.x} cy={point.y} r="4" />
      ))}
      {tickIndexes.map((index) => (
        <text key={index} className={styles.resultsTrendLabel} x={points[index].x} y={bottom + 25} textAnchor="middle">
          {formatShortDate(points[index].date)}
        </text>
      ))}
      {points.length > 1 && (
        <text className={styles.resultsLatestValue} x={points[points.length - 1].x} y={Math.max(top + 10, points[points.length - 1].y - 12)} textAnchor="end">
          {(points[points.length - 1].accuracy * 100).toFixed(1)}%
        </text>
      )}
    </svg>
  );
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en", { day: "numeric", month: "short", timeZone: "UTC" })
    .format(new Date(`${value}T00:00:00Z`));
}

function formatShortDate(value: string) {
  return new Intl.DateTimeFormat("en", { month: "short", day: "numeric", timeZone: "UTC" })
    .format(new Date(`${value}T00:00:00Z`));
}
