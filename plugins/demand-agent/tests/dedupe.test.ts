import { describe, expect, it } from "vitest";
import { deduplicate, normalizeCanonicalUrl } from "../src/domain/dedupe.js";

describe("conversation deduplication", () => {
  it("normalizes tracking parameters", () => expect(normalizeCanonicalUrl("https://www.reddit.com/r/x/post/?utm_source=a#reply")).toBe("https://reddit.com/r/x/post"));
  it("keeps a repeated source record once", () => {
    const item = { source: "reddit" as const, sourceId: "t3_1", canonicalUrl: "https://reddit.com/r/x/1", title: "Need a CRM", body: "Any recommendations?", publishedAt: new Date().toISOString() };
    expect(deduplicate([item, { ...item }])).toHaveLength(1);
  });
});
