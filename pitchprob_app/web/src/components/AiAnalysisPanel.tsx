import type { AiAnalysis, AiDecision, AiProbabilities, MatchDetails, Outcome } from "@/lib/types";
import RequestAiAnalysis from "@/components/RequestAiAnalysis";
import styles from "./ui.module.css";

const outcomeShort: Record<Outcome, string> = { H: "Home", D: "Draw", A: "Away" };

const recommendationCopy: Record<string, string> = {
  retain: "The review found no verified evidence to change the model's forecast.",
  review: "The review flagged points worth checking. The decision engine kept the model's probabilities.",
  propose_adjustment: "The review proposed an adjustment. The decision engine only accepts changes within its validated limits.",
};

function timestampLabel(iso: string) {
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
    timeZone: "UTC", hourCycle: "h23",
  }).format(new Date(iso));
}

/** One probability row of the model -> AI -> final ledger. */
function ProbabilityRow({
  label,
  probabilities,
  highlight = false,
  pick,
}: {
  label: string;
  probabilities: AiProbabilities;
  highlight?: boolean;
  pick?: Outcome | null;
}) {
  if (!probabilities) return null;
  const entries: Array<{ key: Outcome; value: number }> = [
    { key: "H", value: probabilities.H },
    { key: "D", value: probabilities.D },
    { key: "A", value: probabilities.A },
  ];
  return (
    <div className={`${styles.aiProbRow} ${highlight ? styles.aiProbRowFinal : ""}`}>
      <span className={styles.aiProbLabel}>{label}</span>
      <span className={styles.aiProbTrack} aria-hidden="true">
        {entries.map((entry) => (
          <span
            key={entry.key}
            className={`${styles.aiProbSegment} ${pick === entry.key ? styles.aiProbSegmentPick : ""}`}
            style={{ width: `${Math.max(0, entry.value) * 100}%` }}
          />
        ))}
      </span>
      <span className={styles.aiProbValues}>
        {entries.map((entry) => (
          <span key={entry.key} className={pick === entry.key ? styles.aiProbValuePick : undefined}>
            {outcomeShort[entry.key]} <strong>{Math.round(entry.value * 100)}%</strong>
          </span>
        ))}
      </span>
    </div>
  );
}

function FactorList({ heading, factors, tone }: { heading: string; factors: string[]; tone: "for" | "against" }) {
  if (!factors.length) return null;
  return (
    <div className={styles.aiFactors}>
      <h4 className={styles.aiFactorsTitle}>
        <span aria-hidden="true">{tone === "for" ? "+" : "–"}</span> {heading}
      </h4>
      <ul>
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
        <h2 className={styles.sectionTitle} id="ai-heading">AI analysis</h2>
        <div className={styles.calmEmpty}>
          <p className={styles.muted}>
            No AI analysis has been run for this match yet. The AI reviews the model&apos;s
            forecast against verified pre-kickoff evidence — recent form, head-to-head
            history, injuries and lineups where a provider has them.
          </p>
          <RequestAiAnalysis matchId={match.id} />
        </div>
      </section>
    );
  }

  const recommendation = analysis.recommendation ?? "retain";
  const explanation = recommendationCopy[recommendation]
    ?? "The review is recorded below. The decision engine kept the model's probabilities.";
  const adjustmentApplied = decision
    && decision.final_probabilities
    && decision.original_probabilities
    && decision.recommendation !== undefined
    && (["H", "D", "A"] as const).some(
      (key) => decision.final_probabilities![key] !== decision.original_probabilities![key],
    );

  return (
    <section className={styles.section} aria-labelledby="ai-heading">
      <h2 className={styles.sectionTitle} id="ai-heading">AI analysis</h2>

      <p className={styles.plainExplain}>{explanation}</p>

      {decision?.no_pick ? (
        <div className={styles.calmEmpty}>
          <p className={styles.aiNoPickTitle}>No forecast published</p>
          <p className={styles.muted}>
            The evidence available before kickoff did not meet the decision engine&apos;s
            requirements, so this match is not put forward as a prediction.
          </p>
          {missing.length > 0 && (
            <ul className={styles.aiMissingList}>
              {missing.map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          )}
        </div>
      ) : (
        <div className={styles.aiLedger}>
          <ProbabilityRow label="Model forecast" probabilities={decision?.original_probabilities ?? null} />
          {adjustmentApplied && (
            <ProbabilityRow
              label="AI suggested"
              probabilities={decision?.ai_probabilities ?? null}
            />
          )}
          <ProbabilityRow
            label="Final forecast"
            probabilities={decision?.final_probabilities ?? null}
            highlight
            pick={decision?.pick ?? null}
          />
          {!adjustmentApplied && (
            <p className={styles.aiLedgerNote}>
              The AI suggestion did not change the published probabilities.
            </p>
          )}
        </div>
      )}

      <h3 className={styles.subsectionTitle}>What the review found</h3>
      <div className={styles.aiEvidence}>
        <p className={styles.aiEvidenceSummary}>{analysis.evidence_summary || "No summary was returned."}</p>
        <div className={styles.aiFactorColumns}>
          <FactorList heading="Supports the model" factors={analysis.supporting_factors ?? []} tone="for" />
          <FactorList heading="Challenges the model" factors={analysis.challenging_factors ?? []} tone="against" />
        </div>
        {analysis.draw_observations && (
          <p className={styles.aiDrawNote}>
            <strong>Draw:</strong> {analysis.draw_observations}
          </p>
        )}
      </div>

      <h3 className={styles.subsectionTitle}>Data quality</h3>
      {missing.length > 0 ? (
        <div className={styles.aiDataQuality}>
          <p className={styles.aiDataQualityNote}>Not available at the forecast cutoff:</p>
          <ul className={styles.aiMissingList}>
            {missing.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
      ) : (
        <p className={styles.muted}>All key evidence was available at the forecast cutoff.</p>
      )}

      <p className={styles.aiMeta}>
        Analyzed {timestampLabel(analysis.created_at)} UTC
        {analysis.analysis_confidence ? ` · ${analysis.analysis_confidence} confidence` : ""}
        {match.forecast?.model ? ` · model ${match.forecast.model}` : ""}
      </p>
      <p className={styles.aiDisclaimer}>
        The AI review is advisory context, not verified fact. It cannot set probabilities
        directly — every change passes through the decision engine, and the published
        forecast stays a statistical estimate.
      </p>
    </section>
  );
}
