import type { Opportunity } from "../domain/types.js";

export function buildAnalytics(opportunities: Opportunity[]) {
  const byDay = new Map<string, number>();
  const bySource = new Map<string, number>();
  const byCompetitor = new Map<string, { total: number; pain: Record<string, number> }>();
  for (const item of opportunities) {
    const day = item.publishedAt.slice(0, 10);
    byDay.set(day, (byDay.get(day) ?? 0) + 1);
    bySource.set(item.source, (bySource.get(item.source) ?? 0) + 1);
    if (item.competitorMentioned) {
      const current = byCompetitor.get(item.competitorMentioned) ?? { total: 0, pain: {} };
      current.total += 1;
      const pain = item.detectedPain ?? item.signalType.replaceAll("_", " ");
      current.pain[pain] = (current.pain[pain] ?? 0) + 1;
      byCompetitor.set(item.competitorMentioned, current);
    }
  }
  return {
    totals: { opportunities: opportunities.length, highIntent: opportunities.filter((item) => item.scores.intent >= 75).length, responded: opportunities.filter((item) => item.status === "responded").length, converted: opportunities.filter((item) => item.status === "converted").length, attributedRevenueCents: opportunities.reduce((sum, item) => sum + (item.conversionRevenueCents ?? 0), 0) },
    demandOverTime: [...byDay].sort(([a], [b]) => a.localeCompare(b)).map(([date, count]) => ({ date, count })),
    sources: [...bySource].map(([source, count]) => ({ source, count })),
    competitors: [...byCompetitor].map(([competitor, data]) => ({ competitor, ...data })),
  };
}
