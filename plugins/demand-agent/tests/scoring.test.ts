import { describe, expect, it } from "vitest";
import { classifyDeterministically } from "../src/domain/scoring.js";
import type { BusinessProfile, ConversationCandidate } from "../src/domain/types.js";

const business: BusinessProfile = { id: "business", workspaceId: "workspace", name: "CampaignKit", productDescription: "Email marketing", category: "email marketing", idealCustomer: "small agencies", painPoints: ["email automation"], negativeSignals: [], competitors: ["HubSpot"], services: [], jobsToBeDone: ["automate follow-ups"], desiredOutcomes: ["simpler campaigns"], switchingTriggers: ["price increases"], substitutes: ["spreadsheets"], buyingObjections: [], targetGeographies: [], idealCustomerAttributes: [], nonCustomerAttributes: [] };
const candidate = (title: string, body: string): ConversationCandidate => ({ source: "reddit", sourceId: title, canonicalUrl: `https://reddit.com/${encodeURIComponent(title)}`, title, body, publishedAt: new Date().toISOString() });

describe("demand scoring", () => {
  it("ranks explicit switching intent far above generic discussion", () => {
    const strong = classifyDeterministically(candidate("Leaving HubSpot this month", "We're paying $1,200 and need a simpler email automation tool for our five-person agency."), business);
    const weak = classifyDeterministically(candidate("What is email automation?", "This is for a school presentation."), business);
    expect(strong.scores.demandScore).toBeGreaterThan(weak.scores.demandScore + 35);
    expect(strong.signalType).toBe("competitor_alternative");
  });

  it("never recommends outreach for a stale conversation", () => {
    const stale = candidate("Looking for email automation", "We need a simpler email marketing tool. Any recommendations?");
    stale.publishedAt = new Date(Date.now() - 120 * 24 * 60 * 60 * 1_000).toISOString();
    const result = classifyDeterministically(stale, business);
    expect(result.recommendedAction).toBe("do_not_engage");
    expect(result.negativeEvidence).toContain("The conversation is older than its state-specific outreach window.");
  });

  it("never recommends outreach for a closed canonical thread", () => {
    const closed = candidate("Looking for email automation", "We need a simpler email marketing tool. Any recommendations?");
    closed.metadata = { threadStatus: "closed", canonicalFreshnessVerified: true };
    const result = classifyDeterministically(closed, business);
    expect(result.recommendedAction).toBe("do_not_engage");
    expect(result.negativeEvidence).toContain("The canonical conversation is closed and is not open for outreach.");
  });
});
