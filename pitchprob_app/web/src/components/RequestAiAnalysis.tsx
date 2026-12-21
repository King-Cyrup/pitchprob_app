"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import styles from "./ui.module.css";

/**
 * On-demand AI analysis trigger (design section 10.2). Posts to the Next proxy
 * route, which forwards to the FastAPI analyze endpoint; a success refreshes
 * the server-rendered match details so the new analysis appears in place.
 */
export default function RequestAiAnalysis({ matchId }: { matchId: number }) {
  const router = useRouter();
  const [state, setState] = useState<"idle" | "working" | "error">("idle");
  const [message, setMessage] = useState<string | null>(null);

  async function requestAnalysis() {
    setState("working");
    setMessage(null);
    try {
      const response = await fetch(`/api/ai/analyze/${matchId}`, { method: "POST" });
      const body = await response.json().catch(() => null);
      if (!response.ok) {
        setState("error");
        setMessage(body?.detail || "The AI analysis service could not be reached.");
        return;
      }
      setState("idle");
      router.refresh();
    } catch {
      setState("error");
      setMessage("The AI analysis service could not be reached.");
    }
  }

  if (state === "working") {
    return (
      <div className={styles.aiRequest}>
        <p className={styles.aiRequestNote} role="status">
          Analyzing the match with Grok. This usually takes under a minute.
        </p>
      </div>
    );
  }

  return (
    <div className={styles.aiRequest}>
      <button
        type="button"
        className={styles.aiRequestButton}
        onClick={requestAnalysis}
        disabled={state === "error"}
      >
        {state === "error" ? "Retry AI analysis" : "Run AI analysis"}
      </button>
      {message && <p className={styles.aiRequestError} role="alert">{message}</p>}
    </div>
  );
}
