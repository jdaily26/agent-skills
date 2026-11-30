import { describe, expect, it } from "vitest";
import { MemoryRepository } from "../src/services/repository.js";
import type { Opportunity, UserContext } from "../src/domain/types.js";

const a: UserContext = { userId: "a", workspaceId: "a", role: "owner" };
const b: UserContext = { userId: "b", workspaceId: "b", role: "owner" };
const opportunity: Opportunity = { id: "11111111-1111-4111-8111-111111111111", workspaceId: "a", businessId: "business", source: "reddit", sourceId: "source", canonicalUrl: "https://reddit.com/1", title: "Need an alternative", body: "Looking to switch", publishedAt: new Date().toISOString(), signalType: "migration_intent", demandState: "switching", stateConfidence: 90, scores: { fit: 90, pain: 70, intent: 90, urgency: 80, specificity: 70, switchingMomentum: 90, responsePermission: 80, reachability: 80, economicPotential: "moderate", confidence: 90, demandScore: 86, expectedValue: 44, opportunityHalfLifeHours: 720 }, interpretation: { need: "Replace current solution" }, evidence: [], reasons: ["Switching"], uncertainties: [], risks: [], recommendedAction: "respond_now", negativeEvidence: [], status: "new", firstSeenAt: new Date().toISOString(), lastSeenAt: new Date().toISOString(), fetchedAt: new Date().toISOString(), contentHash: "hash", classificationVersion: "test", modelVersion: "test", scoringModelVersion: "test" };

describe("tenant isolation", () => {
  it("never returns workspace A data to workspace B", async () => {
    const repository = new MemoryRepository();
    await repository.upsertOpportunities(a, [opportunity]);
    expect(await repository.listOpportunities(b)).toHaveLength(0);
    expect(await repository.getOpportunity(b, opportunity.id)).toBeNull();
  });
});
