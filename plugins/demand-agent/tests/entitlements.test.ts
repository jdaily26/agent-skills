import { describe, expect, it } from "vitest";
import { checkEntitlement, ENTITLEMENTS } from "../src/domain/entitlements.js";

describe("plan entitlements", () => {
  it("returns structured upgrade state at the limit", () => expect(checkEntitlement("free", "response_draft", ENTITLEMENTS.free.limits.response_draft)).toMatchObject({ allowed: false, upgradeRequired: true, remaining: 0 }));
});
