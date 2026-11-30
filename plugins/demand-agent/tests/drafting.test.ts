import { describe, expect, it } from "vitest";
import { buildDraftingMessages, sanitizeDraft } from "../src/services/drafting.js";
import type { BusinessProfile, Opportunity } from "../src/domain/types.js";

const opportunity = {
  source: "reddit",
  community: "r/Masks",
  title: "Looking for a custom mask",
  body: "I need a wearable mask for an event next month.",
} as Opportunity;

const business = {
  name: "Mask Studio",
  productDescription: "Custom 3D-printed masks",
  services: ["3D modeling", "3D printing"],
} as BusinessProfile;

describe("Reddit response drafting", () => {
  it("adds the requested human Reddit style constraints", () => {
    const messages = buildDraftingMessages({ opportunity, business });
    expect(messages[0].content).toContain("friendly person in the community");
    expect(messages[0].content).toContain("Never use em dashes");
    expect(messages[0].content).toContain("Ask no more than two questions");
    expect(messages[1].content).toContain("Confirmed services: 3D modeling, 3D printing");
  });

  it("removes em dashes from the returned draft", () => {
    expect(sanitizeDraft("I can help — what date is the event?")).toBe("I can help, what date is the event?");
    expect(sanitizeDraft("No em dash here.")).toBe("No em dash here.");
  });
});
