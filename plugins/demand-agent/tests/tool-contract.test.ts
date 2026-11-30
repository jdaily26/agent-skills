import { describe, expect, it } from "vitest";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { InMemoryTransport } from "@modelcontextprotocol/sdk/inMemory.js";
import { createDemandAgentServer } from "../src/server/mcp.js";
import { MemoryRepository } from "../src/services/repository.js";

describe("MCP tool contracts", () => {
  it("publishes standard search/fetch and accurate side-effect annotations", async () => {
    const [clientTransport, serverTransport] = InMemoryTransport.createLinkedPair();
    const server = createDemandAgentServer({ userId: "demo", workspaceId: "demo-workspace", role: "owner" }, new MemoryRepository());
    const client = new Client({ name: "test", version: "1.0.0" });
    await Promise.all([server.connect(serverTransport), client.connect(clientTransport)]);
    const result = await client.listTools();
    const byName = new Map(result.tools.map((tool) => [tool.name, tool]));
    expect(byName.has("search")).toBe(true);
    expect(byName.has("fetch")).toBe(true);
    expect(byName.has("ingest_browser_candidates")).toBe(true);
    expect(byName.has("confirm_business_profile")).toBe(true);
    expect(byName.get("search_demand")?.description).toContain("browser_search_required");
    expect(JSON.stringify(byName.get("ingest_browser_candidates")?.inputSchema)).toContain("canonicalFreshnessVerified");
    expect(JSON.stringify(byName.get("ingest_browser_candidates")?.inputSchema)).toContain("publishedAtLabel");
    expect(byName.get("ingest_browser_candidates")?.annotations?.readOnlyHint).toBe(false);
    expect(byName.get("get_demand_inbox")?.annotations?.readOnlyHint).toBe(true);
    expect(byName.get("dismiss_opportunity")?.annotations?.destructiveHint).toBe(true);
    expect(byName.get("draft_response")?.annotations?.readOnlyHint).toBe(false);
    expect(byName.get("confirm_business_profile")?.annotations?.readOnlyHint).toBe(false);
    await client.close(); await server.close();
  });
});
