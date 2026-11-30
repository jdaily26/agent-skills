import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { InMemoryTransport } from "@modelcontextprotocol/sdk/inMemory.js";
import { DemandService } from "../src/services/demand.js";
import { createDemandAgentServer } from "../src/server/mcp.js";
import { MemoryRepository } from "../src/services/repository.js";

const context = { userId: "demo", workspaceId: "demo-workspace", role: "owner" as const };

describe("browser-assisted demand retrieval", () => {
  beforeEach(() => vi.stubEnv("OPENAI_API_KEY", ""));
  afterEach(() => vi.unstubAllEnvs());

  it("returns an actionable browser handoff instead of requiring provider credentials", async () => {
    const service = new DemandService(new MemoryRepository(), []);
    const result = await service.search(context, { query: "small team email automation" });

    expect(result.state).toBe("browser_search_required");
    if (result.state !== "browser_search_required") throw new Error("Expected browser fallback");
    expect(result.browserFallback.accountRequired).toBe(false);
    expect(result.browserFallback.readOnly).toBe(true);
    expect(result.browserFallback.nextTool).toBe("ingest_browser_candidates");
    expect(result.browserFallback.prohibitedActions).toContain("posting");
    expect(result.hypotheses.length).toBeGreaterThan(0);
  });

  it("scores and stores canonical public evidence collected in the browser", async () => {
    const repository = new MemoryRepository();
    const service = new DemandService(repository, []);
    const result = await service.ingestBrowserCandidates(context, {
      query: "Mailchimp alternatives for a small team",
      minimumScore: 0,
      candidates: [{
        source: "reddit",
        sourceId: "t3_browser-test",
        canonicalUrl: "https://www.reddit.com/r/Emailmarketing/comments/browser-test/example/",
        title: "Looking for a simpler Mailchimp alternative",
        body: "Our five-person business needs email automation and follow-ups. Mailchimp is expensive and we are looking to switch this month. What would you recommend?",
        authorHandle: "u/example",
        community: "r/Emailmarketing",
        publishedAt: new Date().toISOString(),
        metadata: { retrievalMode: "browser_assisted", observedInBrowser: true, publishedAtLabel: "just now", observedAt: new Date().toISOString(), canonicalFreshnessVerified: true, threadStatus: "open" },
      }],
    });

    expect(result.state).toBe("ok");
    expect(result.opportunities).toHaveLength(1);
    expect(result.opportunities[0]?.source).toBe("reddit");
    expect(result.opportunities[0]?.retrievalQuery).toBe("Mailchimp alternatives for a small team");
    expect((result.opportunities[0]?.metadata as Record<string, unknown>)?.retrievalMode).toBe("browser_assisted");
    expect(await repository.listOpportunities(context)).toHaveLength(1);
  });

  it("rejects a Reddit candidate whose canonical URL is not on Reddit", async () => {
    const [clientTransport, serverTransport] = InMemoryTransport.createLinkedPair();
    const server = createDemandAgentServer(context, new MemoryRepository());
    const client = new Client({ name: "test", version: "1.0.0" });
    await Promise.all([server.connect(serverTransport), client.connect(clientTransport)]);

    const result = await client.callTool({
      name: "ingest_browser_candidates",
      arguments: {
        query: "test demand",
        minimumScore: 0,
        candidates: [{
          source: "reddit",
          canonicalUrl: "https://example.com/not-reddit",
          title: "Looking for a product",
          body: "I need a product and would like recommendations.",
          publishedAt: new Date().toISOString(),
          publishedAtLabel: "just now",
          observedAt: new Date().toISOString(),
          canonicalFreshnessVerified: true,
          threadStatus: "open",
        }],
      },
    });
    expect(result.isError).toBe(true);
    expect(result.content).toEqual(expect.arrayContaining([
      expect.objectContaining({ type: "text", text: expect.stringContaining("Reddit candidates must link to reddit.com") }),
    ]));

    await client.close();
    await server.close();
  });

  it("rejects browser evidence without canonical freshness verification", async () => {
    const [clientTransport, serverTransport] = InMemoryTransport.createLinkedPair();
    const server = createDemandAgentServer(context, new MemoryRepository());
    const client = new Client({ name: "test", version: "1.0.0" });
    await Promise.all([server.connect(serverTransport), client.connect(clientTransport)]);

    const result = await client.callTool({
      name: "ingest_browser_candidates",
      arguments: {
        query: "test demand",
        minimumScore: 0,
        candidates: [{
          source: "reddit",
          canonicalUrl: "https://www.reddit.com/r/test/comments/freshness/example/",
          title: "Looking for a product",
          body: "I need a product and would like recommendations.",
          publishedAt: new Date().toISOString(),
        }],
      },
    });

    expect(result.isError).toBe(true);
    expect(result.content).toEqual(expect.arrayContaining([
      expect.objectContaining({ type: "text", text: expect.stringMatching(/publishedAtLabel|canonicalFreshnessVerified|observedAt/) }),
    ]));
    await client.close();
    await server.close();
  });
});
