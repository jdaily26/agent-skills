import { describe, expect, it } from "vitest";
import { evaluationDataset, businessForIndustry } from "../evals/dataset.js";
import { applyTemporalDecay, classifyDeterministically } from "../src/domain/scoring.js";

describe("commercial demand evaluation dataset", () => {
  it("contains at least 100 labeled examples across industries and demand states", () => {
    expect(evaluationDataset).toHaveLength(100);
    expect(new Set(evaluationDataset.map((item) => item.industry)).size).toBeGreaterThanOrEqual(10);
    expect(new Set(evaluationDataset.map((item) => item.expectedState)).size).toBeGreaterThanOrEqual(5);
  });
  it("orders the four HubSpot examples correctly", () => {
    const ids = ["crm-history", "crm-price-question", "crm-alternatives", "crm-cancel"];
    const scores = ids.map((id) => { const item = evaluationDataset.find((value) => value.id === id)!; return classifyDeterministically({ source: "demo", sourceId: id, canonicalUrl: `https://example.com/${id}`, title: item.title, body: item.body, publishedAt: new Date().toISOString() }, businessForIndustry("crm")).scores.demandScore; });
    expect(scores[0]).toBeLessThan(scores[1]); expect(scores[1]).toBeLessThan(scores[2]); expect(scores[2]).toBeLessThan(scores[3]);
  });
  it("uses different half-lives for urgent and strategic demand", () => {
    expect(applyTemporalDecay(90, 168, 12)).toBeLessThan(5);
    expect(applyTemporalDecay(90, 168, 720)).toBeGreaterThan(70);
  });
});
