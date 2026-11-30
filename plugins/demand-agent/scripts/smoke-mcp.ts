import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";

const endpoint = process.argv[2] ?? "http://127.0.0.1:8791/mcp";
const client = new Client({ name: "demand-agent-smoke", version: "1.0.0" });
await client.connect(new StreamableHTTPClientTransport(new URL(endpoint)));
const tools = await client.listTools();
for (const required of ["search", "fetch", "get_demand_inbox", "search_demand", "confirm_business_profile", "draft_response"]) {
  if (!tools.tools.some((tool) => tool.name === required)) throw new Error(`Missing tool: ${required}`);
}
const inbox = await client.callTool({ name: "get_demand_inbox", arguments: {} });
if (!inbox.content.length) throw new Error("Demand Inbox returned no content blocks.");
console.log(JSON.stringify({ ok: true, endpoint, toolCount: tools.tools.length, inboxContentBlocks: inbox.content.length }));
await client.close();
