import AppHeader from "@/components/AppHeader";
import MatchDetailsTabs, { type TeamSide } from "@/components/MatchDetailsTabs";
import { getMatch, getTeamSeasonMatches } from "@/lib/api";
import { notFound } from "next/navigation";
import styles from "@/components/ui.module.css";

type SearchParams = Promise<{ tab?: string; team?: string }>;

export default async function MatchPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: SearchParams;
}) {
  const [{ id }, query] = await Promise.all([params, searchParams]);
  if (!/^\d+$/.test(id) || Number(id) <= 0) {
    notFound();
  }
  const match = await getMatch(Number(id));
  const activeTab = query.tab || "overview";
  const teamSide: TeamSide = query.team === "away" ? "away" : "home";
  const teamMatches = activeTab === "team"
    ? await getTeamSeasonMatches(
        match.competition.code,
        match.competition.season,
        match[teamSide].name,
      )
    : null;
  return (
    <div className={styles.pageGrid}>
      <AppHeader />
      <MatchDetailsTabs
        match={match}
        activeTab={activeTab}
        teamMatches={teamMatches}
        teamMatchesMatchId={teamMatches ? match.id : null}
        teamSide={teamSide}
      />
      <footer className={styles.footer}>Times in UTC · Forecasts are statistical estimates, not betting advice. 18+ only.</footer>
    </div>
  );
}
