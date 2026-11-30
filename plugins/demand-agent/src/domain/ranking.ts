import type { Opportunity } from "./types.js";

export function rankAndDiversify(opportunities: Opportunity[], limit: number): Opportunity[] {
  const sorted = [...opportunities].sort((a, b) => (b.scores.expectedValue * .55 + b.scores.demandScore * .45) - (a.scores.expectedValue * .55 + a.scores.demandScore * .45));
  const selected: Opportunity[] = [];
  const buckets = new Map<string, number>();
  for (const item of sorted) {
    const bucket = `${item.competitorMentioned ?? item.interpretation.likelySolutionCategory ?? "general"}:${item.demandState}`;
    const count = buckets.get(bucket) ?? 0;
    if (count >= 3) continue;
    selected.push(item); buckets.set(bucket, count + 1);
    if (selected.length >= limit) break;
  }
  return selected;
}
