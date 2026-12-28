import type { AiAnalysis, AiDecision, AiProbabilities, MatchDetails, Outcome } from "@/lib/types";
import RequestAiAnalysis from "@/components/RequestAiAnalysis";
import styles from "./ui.module.css";

const outcomeShort: Record<Outcome, string> = { H: "Home", D: "Draw", A: "Away" };

const verdictCopy: Record<string, { label: string; sentence: string }> = {
  retain: {
    label: "No change",
    sentence: "The review found no verified evidence to change the model's forecast.",
  },
  review: {
    label: "Flagged for review",
    sentence: "The review flagged points worth checking. The decision engine kept the model's probabilities.",
  },
  propose_adjustment: {
    label: "Adjustment proposed",
    sentence: "The review proposed an adjustment. The decision engine only accepts changes within its validated limits.",
  },
};

function timestampLabel(iso: string) {
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
    timeZone: "UTC", hourCycle: "h23",
  }).format(new Date(iso));
}

function pct(value: number) {
  return `${Math.round(value * 1000) / 10}%`;
}

const OUTCOMES: Outcome[] = ["H", "D", "A"];

/** The 1X2 market board: one row per forecast version, one column per outcome. */
function MarketBoard({
  decision,
  adjustmentApplied,
}: {
  decision: AiDecision | null;
  adjustmentApplied: boolean;
}) {
  if (!decision) return null;
  const rows: Array<{ label: string; probabilities: AiProbabilities; final?: boolean }> = [
    { label: "Model", probabilities: decision.original_probabilities },
  ];
  if (adjustmentApplied && decision.ai_probabilities) {
    rows.push({ label: "AI", probabilities: decision.ai_probabilities });
  }
  rows.push({ label: "Final", probabilities: decision.final_probabilities, final: true });

  return (
    <div className={styles.aiBoard} role="table" aria-label="Model, AI and final probabilities">
      <div className={styles.aiBoardHead} role="row">
        <span role="columnheader" aria-label="Forecast version" />
        {OUTCOMES.map((key) => (
          <span key={key} role="columnheader" className={styles.aiOutcome}>{outcomeShort[key]}</span>
        ))}
      </div>
      {rows.map((row) => (
        <div
          key={row.label}
          role="row"
          className={`${styles.aiBoardRow} ${row.final ? styles.aiBoardRowFinal : ""}`}
        >
          <span role="rowheader" className={styles.aiBoardLabel}>{row.label}</span>
          {OUTCOMES.map((key) => {
            const value = row.probabilities?.[key];
            if (value == null) return <span key={key} role="cell" className={styles.aiCell} />;
            const isPick = row.final && decision.pick === key;
            return (
              <span key={key} role="cell" className={styles.aiCell}>
                <span className={styles.aiPct}>{pct(value)}</span>
                <span className={styles.aiMeter} aria-hidden="true">
                  <span
                    className={`${styles.aiMeterFill} ${isPick ? styles.aiMeterFillPick : ""}`}
                    style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }}
                  />
                </span>
                {isPick && <span className={styles.aiPickTag}>Pick</span>}
              </span>
            );
          })}
        </div>
      ))}
    </div>
  );
}

function FactorList({ heading, factors, tone }: { heading: string; factors: string[]; tone: "for" | "against" }) {
  if (!factors.length) return null;
  return (
    <div className={styles.aiFactorBlock}>
      <h4 className={styles.aiFactorHead}>
        <span className={styles.aiFactorMark} aria-hidden="true">{tone === "for" ? "+" : "–"}</span>
        {heading}
      </h4>
      <ul className={styles.aiFactorList}>
        {factors.map((factor, index) => (
          <li key={index}>{factor}</li>
        ))}
      </ul>
    </div>
  );
}

export default function AiAnalysisPanel({ match }: { match: MatchDetails }) {
  const analysis: AiAnalysis | null = match.ai_analysis;
  const decision: AiDecision | null = match.decision;
  const missing = analysis?.missing_or_uncertain?.filter(Boolean) ?? [];

  if (!analysis) {
    return (
      <section className={styles.section} aria-labelledby="ai-heading">
        <div className={styles.aiHead}>
          <h2 className={styles.sectionTitle} id="ai-heading">AI analysis</h2>
        </div>
        <div className={styles.aiEmpty}>
          <p className={styles.aiEmptyLead}>
            No AI analysis has been run for this match yet.
          </p>
          <p className={styles.muted}>
            The AI reviews the model&apos;s forecast against verified pre-kickoff evidence —
            recent form, head-to-head history, bookmaker odds, injuries and lineups where a
            provider has them.
          </p>
          <RequestAiAnalysis matchId={match.id} />
        </div>
      </section>
    );
  }

  const recommendation = analysis.recommendation ?? "retain";
  const verdict = verdictCopy[recommendation]
    ?? { label: recommendation, sentence: "The review is recorded below. The decision engine kept the model's probabilities." };

  const adjustmentApplied = Boolean(
    decision
    && decision.final_probabilities
    && decision.original_probabilities
    && (["H", "D", "A"] as const).some(
      (key) => decision.final_probabilities![key] !== decision.original_probabilities![key],
    ),
  );

  return (
    <section className={styles.section} aria-labelledby="ai-heading">
      <div className={styles.aiHead}>
        <h2 className={styles.sectionTitle} id="ai-heading">AI analysis</h2>
        <span className={styles.aiVerdict} data-tone={recommendation}>{verdict.label}</span>
      </div>
      <p className={styles.aiVerdictLine}>{verdict.sentence}</p>

      {decision?.no_pick ? (
        <div className={styles.aiNoPick}>
          <p className={styles.aiNoPickTitle}>No forecast published</p>
          <p className={styles.aiNoPickBody}>
            The evidence available before kickoff did not meet the decision engine&apos;s
            requirements, so this match is not put forward as a prediction.
          </p>
          {missing.length > 0 && (
            <div className={styles.aiChips}>
              {missing.map((item, index) => (
                <span key={index} className={styles.aiChip}>{item}</span>
              ))}
            </div>
          )}
        </div>
      ) : (
        <MarketBoard decision={decision} adjustmentApplied={adjustmentApplied} />
      )}

      <div className={styles.aiReview}>
        <h3 className={styles.aiReviewTitle}>What the review found</h3>
        <p className={styles.aiSummary}>{analysis.evidence_summary || "No summary was returned."}</p>
        <div className={styles.aiFactorColumns}>
          <FactorList heading="Supports the model" factors={analysis.supporting_factors ?? []} tone="for" />
          <FactorList heading="Challenges the model" factors={analysis.challenging_factors ?? []} tone="against" />
        </div>
        {analysis.draw_observations && (
          <p className={styles.aiDraw}>
            <span className={styles.aiDrawLabel}>Draw</span>
            {analysis.draw_observations}
          </p>
        )}
      </div>

      {!(decision?.no_pick && missing.length > 0) && (
        <div className={styles.aiQuality}>
          <h3 className={styles.aiReviewTitle}>Data quality</h3>
          {missing.length > 0 ? (
            <div className={styles.aiChips}>
              {missing.map((item, index) => (
                <span key={index} className={styles.aiChip}>{item}</span>
              ))}
            </div>
          ) : (
            <p className={styles.aiQualityOk}>All key evidence was available at the forecast cutoff.</p>
          )}
        </div>
      )}

      <p className={styles.aiMeta}>
        Analyzed {timestampLabel(analysis.created_at)} UTC
        {analysis.analysis_confidence ? `, ${analysis.analysis_confidence} confidence` : ""}
        {match.forecast?.model ? `, model ${match.forecast.model}` : ""}
      </p>
      <p className={styles.aiDisclaimer}>
        The AI review is advisory context, not verified fact. It cannot set probabilities
        directly — every change passes through the decision engine, and the published
        forecast stays a statistical estimate.
      </p>
    </section>
  );
}
