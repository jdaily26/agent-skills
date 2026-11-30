import cors from "cors";
import express from "express";
import helmet from "helmet";
import { pinoHttp } from "pino-http";
import { RateLimiterMemory } from "rate-limiter-flexible";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { authenticate, protectedResourceMetadata } from "./auth.js";
import { createDemandAgentServer } from "./mcp.js";
import { createRepository } from "../services/repository.js";
import { runDueMonitors } from "../services/scheduled.js";
import { handleStripeWebhook } from "../services/billing.js";

export function createApp() {
  const app = express();
  const repository = createRepository();
  const limiter = new RateLimiterMemory({ points: 120, duration: 60 });
  app.disable("x-powered-by");
  app.use(pinoHttp({ redact: ["req.headers.authorization", "req.headers.cookie"] }));
  app.use(helmet({ contentSecurityPolicy: false }));
  app.use(cors({ origin: false }));
  app.post("/api/webhooks/stripe", express.raw({ type: "application/json", limit: "1mb" }), async (req, res) => {
    try {
      const signature = req.headers["stripe-signature"];
      if (typeof signature !== "string") return res.status(400).json({ error: "missing_signature" });
      return res.json(await handleStripeWebhook(req.body as Buffer, signature));
    } catch (error) {
      req.log.warn({ err: error }, "Stripe webhook rejected");
      return res.status(400).json({ error: "invalid_webhook" });
    }
  });
  app.use(express.json({ limit: "1mb" }));
  app.use(async (req, res, next) => { try { await limiter.consume(req.ip ?? "unknown"); next(); } catch { res.status(429).json({ error: "rate_limited", message: "Too many requests. Try again shortly." }); } });

  app.get("/health", async (_req, res) => res.json({ ok: true, service: "demand-agent", version: "0.1.0", storage: process.env.SUPABASE_URL ? "supabase" : "memory", liveSources: { reddit: Boolean(process.env.REDDIT_CLIENT_ID && process.env.REDDIT_CLIENT_SECRET), publicWeb: process.env.WEB_SEARCH_PROVIDER === "tavily" && Boolean(process.env.TAVILY_API_KEY) } }));
  app.get("/.well-known/oauth-protected-resource", (_req, res) => res.json(protectedResourceMetadata()));
  app.get("/.well-known/oauth-protected-resource/mcp", (_req, res) => res.json(protectedResourceMetadata()));

  app.all("/mcp", authenticate, async (req, res) => {
    const server = createDemandAgentServer(req.userContext!, repository);
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined });
    res.on("close", () => { void transport.close(); void server.close(); });
    try { await server.connect(transport); await transport.handleRequest(req, res, req.body); }
    catch (error) { req.log.error({ err: error }, "MCP request failed"); if (!res.headersSent) res.status(500).json({ jsonrpc: "2.0", error: { code: -32603, message: "Spot Buying Signals couldn't complete that request." }, id: null }); }
  });

  app.post("/api/cron/monitors", async (req, res) => {
    if (!process.env.CRON_SECRET || req.headers.authorization !== `Bearer ${process.env.CRON_SECRET}`) return res.status(401).json({ error: "unauthorized" });
    try { return res.json(await runDueMonitors()); }
    catch (error) { req.log.error({ err: error }, "Monitor run failed"); return res.status(500).json({ error: "monitor_run_failed", message: "The scheduled refresh failed. Existing opportunities are still available." }); }
  });

  app.get("/api/admin/health", authenticate, async (req, res) => {
    if (!['owner','admin'].includes(req.userContext!.role)) return res.status(403).json({ error: "forbidden" });
    const reddit = new (await import("../adapters/reddit.js")).RedditAdapter();
    const web = new (await import("../adapters/public-web.js")).PublicWebAdapter();
    return res.json({ sources: { reddit: await reddit.health(), publicWeb: await web.health() }, storage: process.env.SUPABASE_URL ? "configured" : "memory", auth: process.env.AUTH_REQUIRED === "true" ? "required" : "demo_mode" });
  });
  return app;
}
