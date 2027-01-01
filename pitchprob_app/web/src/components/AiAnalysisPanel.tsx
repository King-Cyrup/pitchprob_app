"use client";

import { useState } from "react";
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

type AiSection = "verdict" | "review" | "evidence";

const AI_SECTIONS: Array<{ id: AiSection; label: string }> = [
  { id: "verdict", label: "Verdict" },
  { id: "review", label: "Review" },
  { id: "evidence", label: "Evidence" },
];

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

type EvidenceRow = { label: string; reason: string | null };

/**
 * Missing-evidence strings arrive in several shapes, all authored by the AI:
 * "bookmaker odds - unavailable; no market cross-check of model probabilities
 * possible.", "Confirmed lineups (no verified lineup provider configured)", or
 * free-form sentences. Split each into a module label (left column) and its
 * reason (right column) for the checklist table, falling back to the raw string.
 */
function evidenceRows(raw: string[]): EvidenceRow[] {
  return raw.filter(Boolean).map((item) => {
    const dashMatch = item.match(
      /^(.+?)\s*[-–—]\s*(?:unavailable|unverified|uncertain)\b[;,.:]?\s*(.*)$/i,
    );
    if (dashMatch) {
      const label = dashMatch[1].trim();
      const reason = dashMatch[2].trim().replace(/[.]$/, "");
      return {
        label: label.charAt(0).toUpperCase() + label.slice(1),
        reason: reason || null,
      };
    }
    const parenMatch = item.match(/^(.{3,80}?)\s*\(([^)]{3,})\)\s*[.?:]?$/);
    if (parenMatch) {
      const label = parenMatch[1].trim();
      const reason = parenMatch[2].trim().replace(/[.]$/, "");
      return {
        label: label.charAt(0).toUpperCase() + label.slice(1),
        reason: reason || null,
      };
    }
    return { label: item, reason: null };
  });
}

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

/** Missing-evidence checklist: module label left, reason right, hairline rows. */
function EvidenceChecklist({ rows }: { rows: EvidenceRow[] }) {
  if (!rows.length) return null;
  return (
    <div className={styles.aiEvidenceList}>
      {rows.map((row, index) => (
        <div key={index} className={styles.aiEvidenceRow}>
          <span className={styles.aiEvidenceLabel}>{row.label}</span>
          <span className={styles.aiEvidenceReason}>
            {row.reason ?? "Not verified at the forecast cutoff."}
          </span>
        </div>
      ))}
    </div>
  );
}

function FactorList({ heading, factors, tone }: { heading: string; factors: string[]; tone: "for" | "against" }) {
  if (!factors.length) return null;
  return (
    <div className={styles.aiFactorBlock}>
      <h4 className={styles.aiFactorHead}>{heading}</h4>
      <ul className={styles.aiFactorList}>
        {factors.map((factor, index) => (
          <li key={index} className={styles.aiFactorItem}>
            <span className={styles.aiFactorMark} aria-hidden="true">{tone === "for" ? "+" : "–"}</span>
            <span className={styles.aiFactorText}>{factor}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function AiAnalysisPanel({ match }: { match: MatchDetails }) {
  const [activeSection, setActiveSection] = useState<AiSection>("verdict");
  const analysis: AiAnalysis | null = match.ai_analysis;
  const decision: AiDecision | null = match.decision;
  const missing = evidenceRows(analysis?.missing_or_uncertain ?? []);

  if (!analysis) {
    return (
      <section className={styles.section} aria-labelledby="ai-heading">
        <div className={styles.aiHead}>
          <h2 className={styles.sectionTitle} id="ai-heading">AI analysis</h2>
        </div>
        <div className={styles.aiPanel}>
          <p className={styles.aiEmptyLead}>
            No AI analysis has been run for this match yet.
          </p>
          <p className={styles.aiPanelBody}>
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

      <div className={styles.aiTabs} role="tablist" aria-label="AI analysis sections">
        {AI_SECTIONS.map((item) => (
          <button
            key={item.id}
            type="button"
            role="tab"
            id={`ai-tab-${item.id}`}
            aria-selected={activeSection === item.id}
            aria-controls={`ai-panel-${item.id}`}
            className={`${styles.aiTab} ${activeSection === item.id ? styles.aiTabActive : ""}`}
            onClick={() => setActiveSection(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>

      {activeSection === "verdict" && (
        <div
          className={styles.aiPanel}
          role="tabpanel"
          id="ai-panel-verdict"
          aria-labelledby="ai-tab-verdict"
        >
          {decision?.no_pick ? (
            <>
              <h3 className={styles.aiPanelTitle}>No forecast published</h3>
              <p className={styles.aiPanelBody}>
                The evidence available before kickoff did not meet the decision engine&apos;s
                requirements, so this match is not put forward as a prediction.
              </p>
            </>
          ) : (
            <>
              <h3 className={styles.aiPanelTitle}>Forecast</h3>
              <MarketBoard decision={decision} adjustmentApplied={adjustmentApplied} />
            </>
          )}
        </div>
      )}

      {activeSection === "review" && (
        <div
          className={styles.aiPanel}
          role="tabpanel"
          id="ai-panel-review"
          aria-labelledby="ai-tab-review"
        >
          <h3 className={styles.aiPanelTitle}>What the review found</h3>
          <p className={styles.aiSummary}>{analysis.evidence_summary || "No summary was returned."}</p>
          <div className={styles.aiFactorColumns}>
            <FactorList heading="Supports the model" factors={analysis.supporting_factors ?? []} tone="for" />
            <FactorList heading="Challenges the model" factors={analysis.challenging_factors ?? []} tone="against" />
          </div>
          {analysis.draw_observations && (
            <p className={styles.aiDraw}>
              <span className={styles.aiDrawLabel}>Draw</span>
              <span>{analysis.draw_observations}</span>
            </p>
          )}
        </div>
      )}

      {activeSection === "evidence" && (
        <div
          className={styles.aiPanel}
          role="tabpanel"
          id="ai-panel-evidence"
          aria-labelledby="ai-tab-evidence"
        >
          <h3 className={styles.aiPanelTitle}>Data quality</h3>
          {missing.length > 0 ? (
            <>
              <p className={styles.aiPanelBody}>
                These modules were missing or unverified when the analysis ran.
              </p>
              <EvidenceChecklist rows={missing} />
            </>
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
