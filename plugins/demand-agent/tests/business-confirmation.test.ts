import { describe, expect, it } from "vitest";
import { MemoryRepository } from "../src/services/repository.js";
import { DemandService } from "../src/services/demand.js";
import type { SourceAdapter } from "../src/adapters/source.js";

const context = { userId: "owner", workspaceId: "confirmation-test", role: "owner" as const };

describe("Business Model confirmation", () => {
  it("requires explicit confirmation before live sensing", async () => {
    const repository = new MemoryRepository();
    const business = await repository.upsertBusiness(context, {
      name: "Acme", productDescription: "Workflow software for finance teams.", idealCustomer: "Finance teams", painPoints: ["manual reconciliation"], negativeSignals: [], competitors: [], services: [], jobsToBeDone: [], desiredOutcomes: [], switchingTriggers: [], substitutes: [], buyingObjections: [], targetGeographies: [], idealCustomerAttributes: [], nonCustomerAttributes: [],
    });
    const adapter = { id: "public_web", enabled: true, search: async () => [], normalize: () => { throw new Error("unused"); }, getCanonicalId: () => "unused", fetchThread: async () => { throw new Error("unused"); }, health: async () => ({ ok: true, detail: "test" }) } satisfies SourceAdapter;
    const service = new DemandService(repository, [adapter]);
    expect((await service.search(context, { query: "reconciliation" })).state).toBe("confirmation_required");
    await repository.confirmBusiness(context, business.id);
    expect((await service.search(context, { query: "reconciliation" })).state).toBe("ok");
  });
});
