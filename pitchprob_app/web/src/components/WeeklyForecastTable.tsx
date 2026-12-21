"use client";

import Link from "next/link";
import { ChevronDown } from "lucide-react";
import { useState } from "react";
import ProbabilityBar from "@/components/ProbabilityBar";
import TeamBadge from "@/components/TeamBadge";
import type { WeeklySlateResponse } from "@/lib/types";
import styles from "./ui.module.css";

type WeeklyPick = WeeklySlateResponse["result_slate"]["picks"][number];

const leagueOrder = ["PL", "PD", "SA", "BL1"];

function kickoffLabel(value: string) {
  return new Intl.DateTimeFormat("en-GB", {
    weekday: "short", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit",
    timeZone: "UTC", hourCycle: "h23",
  }).format(new Date(value));
}

function percent(value: number) {
  return new Intl.NumberFormat("en", {
    style: "percent", maximumFractionDigits: 0,
  }).format(value);
}

export default function WeeklyForecastTable({ picks }: { picks: WeeklyPick[] }) {
  const [selectedLeague, setSelectedLeague] = useState("all");
  const leagues = Array.from(
    new Map(picks.map((pick) => [pick.league, {
      code: pick.league,
      name: pick.league_name,
      emblemUrl: pick.league_emblem_url,
      count: 0,
    }])).values(),
  ).map((league) => ({
    ...league,
    count: picks.filter((pick) => pick.league === league.code).length,
  })).sort((a, b) => {
    const aOrder = leagueOrder.indexOf(a.code);
    const bOrder = leagueOrder.indexOf(b.code);
    return (aOrder < 0 ? leagueOrder.length : aOrder) - (bOrder < 0 ? leagueOrder.length : bOrder);
  });
  const visiblePicks = selectedLeague === "all"
    ? picks
    : picks.filter((pick) => pick.league === selectedLeague);
  const groups = Array.from(
    visiblePicks.reduce((map, pick) => {
      const current = map.get(pick.league) ?? {
        code: pick.league,
        name: pick.league_name,
        emblemUrl: pick.league_emblem_url,
        picks: [] as WeeklyPick[],
      };
      current.picks.push(pick);
      map.set(pick.league, current);
      return map;
    }, new Map<string, { code: string; name: string; emblemUrl: string | null; picks: WeeklyPick[] }>())
      .values(),
  ).sort((a, b) => {
    const aBest = Math.max(...a.picks.map((pick) => pick.p));
    const bBest = Math.max(...b.picks.map((pick) => pick.p));
    return bBest - aBest || a.name.localeCompare(b.name);
  });

  return (
    <>
      <nav className={styles.weeklyFilters} aria-label="Filter forecasts by league">
        <button type="button" aria-pressed={selectedLeague === "all"} onClick={() => setSelectedLeague("all")}>
          All ({picks.length})
        </button>
        {leagues.map((league) => (
          <button key={league.code} type="button" aria-pressed={selectedLeague === league.code}
            onClick={() => setSelectedLeague(league.code)}>
            {league.name} ({league.count})
          </button>
        ))}
      </nav>

      <div className={styles.weeklyTable}>
        <div className={styles.weeklyTableHeader} aria-hidden="true">
          <span>Date &amp; time (UTC)</span>
          <span>Match</span>
          <span>Prediction</span>
          <span>Probability</span>
          <span />
        </div>
        {groups.map((group) => (
          <details className={styles.weeklyLeagueGroup} key={group.code} open>
            <summary className={styles.weeklyLeagueSummary}>
              {group.emblemUrl && <img src={group.emblemUrl} alt="" />}
              <strong>{group.name}</strong>
              <span>({group.picks.length})</span>
              <ChevronDown aria-hidden="true" />
            </summary>
            <div className={styles.weeklyRows}>
              {group.picks.map((pick) => (
                <details className={styles.weeklyRow} key={pick.id}>
                  <summary className={styles.weeklyRowSummary}>
                    <time className={styles.weeklyRowDate} dateTime={pick.kickoff_utc}>
                      {kickoffLabel(pick.kickoff_utc)}
                    </time>
                    <span className={styles.weeklyRowMatch}>
                      <span className={styles.weeklyTeam}>
                        <TeamBadge name={pick.home} crest={pick.home_crest} />
                        <strong>{pick.home}</strong>
                      </span>
                      <span className={styles.weeklyVersus}>vs</span>
                      <span className={`${styles.weeklyTeam} ${styles.weeklyAwayTeam}`}>
                        <TeamBadge name={pick.away} crest={pick.away_crest} />
                        <strong>{pick.away}</strong>
                      </span>
                    </span>
                    <span className={styles.weeklyRowPrediction}>{pick.label}</span>
                    <strong className={styles.weeklyRowProbability}>{percent(pick.p)}</strong>
                    <ChevronDown className={styles.weeklyRowChevron} aria-hidden="true" />
                  </summary>
                  <div className={styles.weeklyRowDetails}>
                    <div className={styles.weeklyH2h}>
                      <div className={styles.weeklyH2hHeading}>
                        <strong>Head-to-head</strong>
                        <span>{pick.h2h.meetings ? `Last ${pick.h2h.meetings} meetings` : "No previous meetings"}</span>
                      </div>
                      {pick.h2h.meetings > 0 && (
                        <div className={styles.weeklyH2hStats}>
                          <div><span>{pick.home}</span><strong>{pick.h2h.home_wins} wins</strong></div>
                          <div><span>Draws</span><strong>{pick.h2h.draws}</strong></div>
                          <div><span>{pick.away}</span><strong>{pick.h2h.away_wins} wins</strong></div>
                        </div>
                      )}
                    </div>
                    <div className={styles.weeklyRowForecast}>
                      <p>Selected prediction: <strong>{pick.label} · {percent(pick.p)}</strong></p>
                      <ProbabilityBar forecast={{
                        p_home: pick.probs.H,
                        p_draw: pick.probs.D,
                        p_away: pick.probs.A,
                        pick: pick.event,
                      }} />
                    </div>
                    <Link className={styles.weeklyScoreLink} href={`/match/${pick.id}`}>
                      Open match details
                    </Link>
                  </div>
                </details>
              ))}
            </div>
          </details>
        ))}
      </div>
    </>
  );
}
