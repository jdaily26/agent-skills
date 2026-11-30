import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { registerAppResource, registerAppTool, RESOURCE_MIME_TYPE } from "@modelcontextprotocol/ext-apps/server";
import { z } from "zod";
import type { UserContext } from "../domain/types.js";
import { buildDemandVocabularyGraph } from "../domain/vocabulary.js";
import { RedditAdapter } from "../adapters/reddit.js";
import { PublicWebAdapter } from "../adapters/public-web.js";
import { DemandService } from "../services/demand.js";
import { draftHelpfulResponse } from "../services/drafting.js";
import { buildAnalytics } from "../services/analytics.js";
import type { Repository } from "../services/repository.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WIDGET_URI = "ui://demand-agent/inbox-v1.html";
const statuses = ["new", "reviewing", "saved", "responded", "converted", "dismissed"] as const;
const sources = ["reddit", "public_web"] as const;

function isPublicHttpUrl(value: string) {
  try {
    const url = new URL(value);
    if (!['http:', 'https:'].includes(url.protocol)) return false;
    if (/^(localhost|127\.|10\.|192\.168\.|169\.254\.|::1$|0\.0\.0\.0$)/i.test(url.hostname)) return false;
    if (/^172\.(1[6-9]|2\d|3[01])\./.test(url.hostname)) return false;
    return true;
  } catch {
    return false;
  }
}

const browserCandidateSchema = z.object({
  source: z.enum(sources),
  sourceId: z.string().min(1).max(500).optional(),
  canonicalUrl: z.string().url().max(2_000),
  title: z.string().min(1).max(500),
  body: z.string().min(1).max(30_000),
  authorHandle: z.string().max(160).optional(),
  community: z.string().max(160).optional(),
  publishedAt: z.string().datetime(),
  publishedAtLabel: z.string().min(1).max(120),
  observedAt: z.string().datetime(),
  canonicalFreshnessVerified: z.literal(true),
  threadStatus: z.enum(["open", "closed", "resolved", "deleted", "removed", "unknown"]),
}).superRefine((candidate, issue) => {
  if (!isPublicHttpUrl(candidate.canonicalUrl)) {
    issue.addIssue({ code: z.ZodIssueCode.custom, path: ["canonicalUrl"], message: "A public HTTP(S) URL is required." });
    return;
  }
  const hostname = new URL(candidate.canonicalUrl).hostname.toLowerCase();
  if (candidate.source === "reddit" && hostname !== "reddit.com" && !hostname.endsWith(".reddit.com")) {
    issue.addIssue({ code: z.ZodIssueCode.custom, path: ["canonicalUrl"], message: "Reddit candidates must link to reddit.com." });
  }
  if (new Date(candidate.publishedAt).getTime() > Date.now() + 300_000) {
    issue.addIssue({ code: z.ZodIssueCode.custom, path: ["publishedAt"], message: "Published time cannot be in the future." });
  }
  const observedAt = new Date(candidate.observedAt).getTime();
  if (observedAt > Date.now() + 300_000) {
    issue.addIssue({ code: z.ZodIssueCode.custom, path: ["observedAt"], message: "Observation time cannot be in the future." });
  }
  if (observedAt < Date.now() - 30 * 60_000) {
    issue.addIssue({ code: z.ZodIssueCode.custom, path: ["observedAt"], message: "Canonical freshness must be verified within 30 minutes of ingestion." });
  }
  if (new Date(candidate.publishedAt).getTime() > observedAt + 300_000) {
    issue.addIssue({ code: z.ZodIssueCode.custom, path: ["publishedAt"], message: "Published time cannot be later than the canonical-page observation." });
  }
});

function widgetHtml() {
  const candidates = [
    path.resolve(__dirname, "../../widget/index.html"),
    path.resolve(__dirname, "../../../dist/widget/index.html"),
  ];
  const match = candidates.find((candidate) => fs.existsSync(candidate));
  if (!match) return "<!doctype html><meta charset='utf-8'><main style='font:14px system-ui;padding:20px'>Spot Buying Signals UI has not been built. Run <code>npm run build:widget</code>.</main>";
  return fs.readFileSync(match, "utf8");
}

const toolMeta = { ui: { resourceUri: WIDGET_URI }, "openai/outputTemplate": WIDGET_URI, "openai/toolInvocation/invoking": "Reading demand signals…", "openai/toolInvocation/invoked": "Demand signals ready", "openai/widgetAccessible": true } as const;
const readOnly = { readOnlyHint: true, destructiveHint: false, openWorldHint: false, idempotentHint: true } as const;
const openWorldRead = { ...readOnly, openWorldHint: true } as const;
const mutating = { readOnlyHint: false, destructiveHint: false, openWorldHint: false, idempotentHint: true } as const;

function resultText(text: string, structuredContent?: Record<string, unknown>, withUi = false) {
  return { content: [{ type: "text" as const, text }], ...(structuredContent ? { structuredContent } : {}), ...(withUi ? { _meta: toolMeta } : {}) };
}

export function createDemandAgentServer(context: UserContext, repository: Repository) {
  const server = new McpServer(
    { name: "demand-agent", version: "0.1.0" },
    { instructions: "Find and explain real demand signals for the authenticated workspace. Never present demo data as live. Drafts are never published. Use stable opportunity IDs for follow-up actions." },
  );
  const demand = new DemandService(repository, [new RedditAdapter(), new PublicWebAdapter()]);

  server.registerTool("search", {
    title: "Search Spot Buying Signals",
    description: "Use this when ChatGPT needs to search the workspace's indexed demand opportunities using the standard connector search contract.",
    inputSchema: { query: z.string().min(1).max(500) },
    annotations: readOnly,
  }, async ({ query }) => {
    const items = await repository.listOpportunities(context, { limit: 50 });
    const terms = query.toLowerCase().split(/\W+/).filter(Boolean);
    const results = items.filter((item) => terms.every((term) => `${item.title} ${item.body}`.toLowerCase().includes(term))).map((item) => ({ id: item.id, title: item.title, url: item.canonicalUrl }));
    return { content: [{ type: "text", text: JSON.stringify({ results }) }] };
  });

  server.registerTool("fetch", {
    title: "Fetch Demand Opportunity",
    description: "Use this when ChatGPT needs the full text and canonical source URL for one indexed demand opportunity.",
    inputSchema: { id: z.string().uuid() },
    annotations: readOnly,
  }, async ({ id }) => {
    const item = await repository.getOpportunity(context, id);
    if (!item) return { content: [{ type: "text", text: JSON.stringify({ id, title: "Not found", text: "This opportunity does not exist in the authenticated workspace.", url: "" }) }] };
    return { content: [{ type: "text", text: JSON.stringify({ id: item.id, title: item.title, text: item.body, url: item.canonicalUrl, metadata: { source: item.source, demandScore: item.scores.demandScore, signalType: item.signalType } }) }] };
  });

  server.registerTool("get_business_profile", {
    title: "Review business model",
    description: "Use this before searching when the user wants to review what Spot Buying Signals thinks the business sells, who it serves, which jobs and pains matter, and which competitors or substitutes exist.",
    inputSchema: {}, annotations: readOnly,
  }, async () => {
    const business = await repository.getBusiness(context);
    const graph = business ? await repository.getConceptGraph(context, business.id) : null;
    return resultText(business ? `Spot Buying Signals has a Business Model for ${business.name}.${business.confirmedAt ? " It is confirmed." : " Confirm or correct it before relying on targeting."}` : "No Business Model is saved yet.", { business, vocabularyGraph: graph, confirmationRequired: Boolean(business && !business.confirmedAt) });
  });

  server.registerTool("confirm_business_profile", {
    title: "Confirm business model",
    description: "Use this only after the user reviews the saved Business Model and explicitly confirms it is accurate enough to drive live demand sensing.",
    inputSchema: { businessId: z.string() },
    annotations: mutating,
  }, async ({ businessId }) => {
    const business = await repository.confirmBusiness(context, businessId);
    return resultText(`Confirmed the Business Model for ${business.name}. Live sensing can now use it.`, { business, confirmationRequired: false });
  });

  server.registerTool("update_business_profile", {
    title: "Set up business targeting",
    description: "Use this when a user provides or corrects the business, product, ideal customer, competitor, pain-point, or negative-signal targeting Spot Buying Signals should remember.",
    inputSchema: {
      name: z.string().min(1).max(120), website: z.string().url().optional(), productDescription: z.string().min(10).max(2_000), category: z.string().max(120).optional(), idealCustomer: z.string().min(3).max(1_000), painPoints: z.array(z.string().max(160)).max(30), negativeSignals: z.array(z.string().max(160)).max(30).default([]), competitors: z.array(z.string().max(120)).max(30).default([]), services: z.array(z.string().max(160)).max(30).default([]), jobsToBeDone: z.array(z.string().max(200)).max(40).default([]), desiredOutcomes: z.array(z.string().max(200)).max(40).default([]), switchingTriggers: z.array(z.string().max(160)).max(30).default([]), substitutes: z.array(z.string().max(160)).max(30).default([]), buyingObjections: z.array(z.string().max(200)).max(30).default([]), pricingContext: z.string().max(500).optional(), targetGeographies: z.array(z.string().max(120)).max(30).default([]), customerMaturity: z.string().max(500).optional(), idealCustomerAttributes: z.array(z.string().max(160)).max(40).default([]), nonCustomerAttributes: z.array(z.string().max(160)).max(40).default([]),
    },
    annotations: mutating,
  }, async (input) => {
    const business = await repository.upsertBusiness(context, input);
    const graph = buildDemandVocabularyGraph(business);
    await repository.replaceConceptGraph(context, business.id, graph);
    return resultText(`Saved the Business Model and built a ${graph.concepts.length}-concept Demand Vocabulary Graph for ${business.name}. Review it before the first live search.`, { view: "onboarding", business, vocabularyGraph: graph, confirmationRequired: true }, true);
  });

  registerAppTool(server, "search_demand", {
    title: "Search live demand",
    description: "Use this when the user wants to discover current public conversations where people may be looking for their product, an alternative, or help with a relevant problem. If it returns browser_search_required, continue automatically with a read-only computer-browser search and then call ingest_browser_candidates; never ask for Reddit credentials or substitute demo data.",
    inputSchema: { query: z.string().min(2).max(500), sources: z.array(z.enum(sources)).optional(), minimumScore: z.number().min(0).max(100).default(55), limit: z.number().int().min(1).max(100).default(30) },
    annotations: openWorldRead,
    _meta: toolMeta,
  }, async (input) => {
    const found = await demand.search(context, input);
    return resultText(found.message, { view: "inbox", ...found, generatedAt: new Date().toISOString() }, true);
  });

  registerAppTool(server, "ingest_browser_candidates", {
    title: "Score browser-discovered demand",
    description: "Use this only after a read-only computer-browser search has opened each canonical public conversation and freshly verified its canonical publication date and thread status. It validates, freshness-gates, scores, deduplicates, and saves that visible evidence to the Demand Inbox. Never submit inferred posts, search-result timestamps, private content, cookies, or demo data.",
    inputSchema: {
      query: z.string().min(2).max(500),
      candidates: z.array(browserCandidateSchema).min(1).max(50),
      minimumScore: z.number().min(0).max(100).default(55),
      limit: z.number().int().min(1).max(50).default(20),
    },
    annotations: { ...openWorldRead, readOnlyHint: false },
    _meta: toolMeta,
  }, async ({ candidates, ...input }) => {
    const normalized = candidates.map(({ publishedAtLabel, observedAt, canonicalFreshnessVerified, threadStatus, ...candidate }) => ({
      ...candidate,
      sourceId: candidate.sourceId ?? candidate.canonicalUrl,
      metadata: { retrievalMode: "browser_assisted", observedInBrowser: true, publishedAtLabel, observedAt, canonicalFreshnessVerified, threadStatus },
    }));
    const found = await demand.ingestBrowserCandidates(context, { ...input, candidates: normalized });
    return resultText(found.message, { view: "inbox", ...found, generatedAt: new Date().toISOString() }, true);
  });

  registerAppTool(server, "get_demand_inbox", {
    title: "Open Demand Inbox",
    description: "Use this when the user wants their prioritized opportunities, best leads today, saved items, or a filtered Demand Inbox.",
    inputSchema: { status: z.enum(statuses).optional(), source: z.enum(["reddit", "public_web", "demo"]).optional(), minimumScore: z.number().min(0).max(100).default(0), limit: z.number().int().min(1).max(100).default(25) },
    annotations: readOnly,
    _meta: toolMeta,
  }, async (filters) => {
    const business = await repository.getBusiness(context);
    const opportunities = await repository.listOpportunities(context, filters);
    const monitors = await repository.listMonitors(context);
    return resultText(opportunities.length ? `Your Demand Inbox has ${opportunities.length} matching opportunities.` : "No opportunities match this view. Your monitoring configuration is shown in the empty state.", { view: business ? "inbox" : "onboarding", state: business ? "ok" : "onboarding_required", business, opportunities, monitors, generatedAt: new Date().toISOString() }, true);
  });

  registerAppTool(server, "get_opportunity", {
    title: "Inspect opportunity",
    description: "Use this when the user wants full context, score explanations, response strategy, or evidence for one demand opportunity.",
    inputSchema: { opportunityId: z.string().uuid() }, annotations: readOnly, _meta: toolMeta,
  }, async ({ opportunityId }) => {
    const opportunity = await repository.getOpportunity(context, opportunityId);
    return opportunity ? resultText(`Opened “${opportunity.title}”.`, { view: "detail", opportunity }, true) : resultText("That opportunity is not available in this workspace.", { view: "error", message: "Opportunity not found." }, true);
  });

  server.registerTool("explain_opportunity", {
    title: "Explain opportunity",
    description: "Use this when the user asks why an opportunity matters, how sure Spot Buying Signals is, which evidence supports it, what could make it wrong, or what action is appropriate.",
    inputSchema: { opportunityId: z.string().uuid() }, annotations: readOnly,
  }, async ({ opportunityId }) => {
    const item = await repository.getOpportunity(context, opportunityId);
    if (!item) return resultText("That opportunity is not available in this workspace.", { state: "not_found" });
    return resultText(`This is a ${item.demandState.replaceAll("_", " ")} signal with Demand Score ${item.scores.demandScore} and confidence ${item.scores.confidence}.`, { opportunityId: item.id, state: item.demandState, stateConfidence: item.stateConfidence, meaning: item.interpretation, evidence: item.evidence, reasons: item.reasons, uncertainty: item.uncertainties, risks: item.risks, negativeEvidence: item.negativeEvidence, recommendedAction: item.recommendedAction, scores: item.scores });
  });

  server.registerTool("analyze_competitor", {
    title: "Analyze competitor demand",
    description: "Use this when the user wants complaints, alternatives, pricing concerns, or demand themes around a named competitor.",
    inputSchema: { competitor: z.string().min(1).max(120), minimumScore: z.number().min(0).max(100).default(0) }, annotations: readOnly,
  }, async ({ competitor, minimumScore }) => {
    const opportunities = (await repository.listOpportunities(context, { minimumScore, limit: 100 })).filter((item) => item.competitorMentioned?.toLowerCase() === competitor.toLowerCase());
    const themes = [...new Set(opportunities.map((item) => item.detectedPain ?? item.signalType.replaceAll("_", " ")))];
    return resultText(`Found ${opportunities.length} opportunities mentioning ${competitor}.`, { competitor, count: opportunities.length, themes, opportunities: opportunities.slice(0, 10) });
  });

  server.registerTool("analyze_demand_patterns", {
    title: "Analyze demand patterns",
    description: "Use this when the user asks what people want, which problems repeat, what changed, or which product opportunities are emerging.",
    inputSchema: { dateRangeDays: z.number().int().min(1).max(365).default(30), minimumScore: z.number().min(0).max(100).default(0) }, annotations: readOnly,
  }, async ({ dateRangeDays, minimumScore }) => {
    const cutoff = Date.now() - dateRangeDays * 86_400_000;
    const opportunities = (await repository.listOpportunities(context, { minimumScore, limit: 500 })).filter((item) => new Date(item.publishedAt).getTime() >= cutoff);
    const counts = opportunities.reduce<Record<string, number>>((acc, item) => { acc[item.signalType] = (acc[item.signalType] ?? 0) + 1; return acc; }, {});
    return resultText(`Analyzed ${opportunities.length} signals across the last ${dateRangeDays} days.`, { dateRangeDays, patterns: Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([type, count]) => ({ type, count })) });
  });

  server.registerTool("analyze_demand_cluster", {
    title: "Analyze a demand cluster",
    description: "Use this when the user wants repeated needs, workarounds, desired outcomes, or related commercial signals grouped into one durable demand pattern.",
    inputSchema: { topic: z.string().min(2).max(160), dateRangeDays: z.number().int().min(7).max(365).default(56) }, annotations: readOnly,
  }, async ({ topic, dateRangeDays }) => {
    const cutoff = Date.now() - dateRangeDays * 86_400_000;
    const items = (await repository.listOpportunities(context, { limit: 1_000 })).filter((item) => new Date(item.publishedAt).getTime() >= cutoff && `${item.title} ${item.body} ${item.interpretation.need}`.toLowerCase().includes(topic.toLowerCase()));
    const states = items.reduce<Record<string, number>>((acc, item) => { acc[item.demandState] = (acc[item.demandState] ?? 0) + 1; return acc; }, {});
    return resultText(items.length >= 5 ? `Found a ${items.length}-signal cluster around ${topic}.` : `Only ${items.length} matching signals exist; that is not enough to claim a durable cluster.`, { topic, sampleSize: items.length, sufficientEvidence: items.length >= 5, states, commonNeeds: [...new Set(items.map((item) => item.interpretation.need))].slice(0, 10), representativeOpportunityIds: items.slice(0, 5).map((item) => item.id) });
  });

  server.registerTool("analyze_market_shift", {
    title: "Analyze a market shift",
    description: "Use this when the user asks what demand is accelerating or changing. Requires a stated period, baseline, sample size, and confidence; it never labels raw mention volume as a trend.",
    inputSchema: { topic: z.string().min(2).max(160), windowDays: z.number().int().min(7).max(90).default(28) }, annotations: readOnly,
  }, async ({ topic, windowDays }) => {
    const items = (await repository.listOpportunities(context, { limit: 2_000 })).filter((item) => `${item.title} ${item.body} ${item.interpretation.need}`.toLowerCase().includes(topic.toLowerCase()));
    const now = Date.now(); const windowMs = windowDays * 86_400_000;
    const current = items.filter((item) => new Date(item.publishedAt).getTime() >= now - windowMs).length;
    const baseline = items.filter((item) => { const time = new Date(item.publishedAt).getTime(); return time < now - windowMs && time >= now - windowMs * 2; }).length;
    const sufficientEvidence = current >= 10 && baseline >= 5;
    const changePercent = baseline ? Math.round((current - baseline) / baseline * 100) : null;
    return resultText(sufficientEvidence ? `${topic} demand changed ${changePercent! >= 0 ? "+" : ""}${changePercent}% versus the prior ${windowDays}-day baseline.` : `There is not enough evidence to call ${topic} a market shift.`, { topic, periodDays: windowDays, currentSampleSize: current, baselineSampleSize: baseline, changePercent, sufficientEvidence, confidence: sufficientEvidence ? Math.min(95, 55 + Math.floor((current + baseline) / 3)) : Math.min(49, current + baseline) });
  });

  registerAppTool(server, "get_demand_analytics", {
    title: "Open demand analytics",
    description: "Use this when the user wants demand over time, source mix, competitor intelligence, conversions, or attributed revenue.",
    inputSchema: { dateRangeDays: z.number().int().min(1).max(365).default(30) }, annotations: readOnly, _meta: toolMeta,
  }, async ({ dateRangeDays }) => {
    const cutoff = Date.now() - dateRangeDays * 86_400_000;
    const opportunities = (await repository.listOpportunities(context, { limit: 1_000 })).filter((item) => new Date(item.publishedAt).getTime() >= cutoff);
    return resultText(`Demand analytics for the last ${dateRangeDays} days are ready.`, { view: "analytics", analytics: buildAnalytics(opportunities), generatedAt: new Date().toISOString() }, true);
  });

  for (const [name, nextStatus, description] of [
    ["save_opportunity", "saved", "Use this when the user deliberately saves one demand opportunity for later."],
    ["dismiss_opportunity", "dismissed", "Use this when the user deliberately dismisses one opportunity from the active inbox."],
  ] as const) {
    server.registerTool(name, { title: nextStatus === "saved" ? "Save opportunity" : "Dismiss opportunity", description, inputSchema: { opportunityId: z.string().uuid() }, annotations: { ...mutating, destructiveHint: nextStatus === "dismissed" } }, async ({ opportunityId }) => {
      const opportunity = await repository.updateOpportunity(context, opportunityId, { status: nextStatus });
      return resultText(`Marked “${opportunity.title}” as ${nextStatus}.`, { opportunity });
    });
  }

  server.registerTool("mark_opportunity_status", {
    title: "Update opportunity status",
    description: "Use this when the user deliberately marks an opportunity as reviewing, saved, responded, converted, new, or dismissed; revenue is optional only for converted opportunities.",
    inputSchema: { opportunityId: z.string().uuid(), status: z.enum(statuses), conversionRevenueCents: z.number().int().min(0).optional() }, annotations: mutating,
  }, async ({ opportunityId, status, conversionRevenueCents }) => {
    const opportunity = await repository.updateOpportunity(context, opportunityId, { status, conversionRevenueCents });
    return resultText(`Updated “${opportunity.title}” to ${status}.`, { opportunity });
  });

  server.registerTool("create_monitor", {
    title: "Create demand monitor",
    description: "Use this when the user deliberately creates a recurring commercial-demand monitor with an attention budget, sources, frequency, and quality threshold.",
    inputSchema: { businessId: z.string(), name: z.string().min(1).max(120), query: z.string().min(2).max(500), sources: z.array(z.enum(sources)).min(1), frequency: z.enum(["hourly", "daily", "weekly"]), minimumScore: z.number().min(0).max(100).default(65), attentionBudget: z.union([z.literal(5), z.literal(10), z.literal("all")]).default(5), enabled: z.boolean().default(true) }, annotations: mutating,
  }, async (input) => {
    const monitor = await repository.upsertMonitor(context, input);
    return resultText(`Created monitor “${monitor.name}” with an attention budget of ${monitor.attentionBudget}.`, { monitor });
  });

  server.registerTool("update_monitor", {
    title: "Update demand monitor",
    description: "Use this when the user deliberately changes an existing demand monitor, its concepts, sources, frequency, threshold, attention budget, or enabled state.",
    inputSchema: { id: z.string().uuid(), businessId: z.string(), name: z.string().min(1).max(120), query: z.string().min(2).max(500), sources: z.array(z.enum(sources)).min(1), frequency: z.enum(["hourly", "daily", "weekly"]), minimumScore: z.number().min(0).max(100).default(65), attentionBudget: z.union([z.literal(5), z.literal(10), z.literal("all")]).default(5), enabled: z.boolean().default(true) }, annotations: mutating,
  }, async (input) => {
    const monitor = await repository.upsertMonitor(context, input);
    return resultText(`Updated monitor “${monitor.name}”.`, { monitor });
  });

  server.registerTool("draft_response", {
    title: "Draft a helpful response",
    description: "Use this when the user asks for a helpful, community-native response draft to an opportunity. Reddit drafts default to concise, conversational peer language with no em dashes. This creates a draft only and never posts it.",
    inputSchema: { opportunityId: z.string().uuid(), tone: z.enum(["helpful", "concise", "technical"]).default("helpful"), lessPromotional: z.boolean().default(true) }, annotations: { ...mutating, idempotentHint: false },
  }, async ({ opportunityId, tone, lessPromotional }) => {
    const opportunity = await repository.getOpportunity(context, opportunityId);
    const business = await repository.getBusiness(context);
    if (!opportunity || !business) return resultText("The opportunity or business profile is unavailable.", { state: "not_found" });
    const response = await draftHelpfulResponse({ opportunity, business, tone, lessPromotional });
    if (response.state === "ok") await repository.recordUsage(context, "response_draft");
    return resultText(response.state === "ok" ? "Draft created. Review it before posting anywhere." : response.warnings[0], { ...response, opportunityId });
  });

  registerAppResource(server, "Spot Buying Signals workspace", WIDGET_URI, {
    mimeType: RESOURCE_MIME_TYPE,
    description: "Responsive Demand Inbox, opportunity detail, onboarding, and analytics UI.",
    _meta: {
      ui: {
        csp: { connectDomains: [process.env.PUBLIC_BASE_URL ?? "http://127.0.0.1:8791"], resourceDomains: [] },
        domain: process.env.WIDGET_DOMAIN ?? process.env.PUBLIC_BASE_URL ?? "http://127.0.0.1:8791",
        prefersBorder: false,
      },
      "openai/widgetDescription": "A decision-focused Demand Inbox showing explainable opportunity scores, evidence, and user-controlled actions.",
      "openai/widgetPrefersBorder": false,
    },
  }, async () => ({ contents: [{ uri: WIDGET_URI, mimeType: RESOURCE_MIME_TYPE, text: widgetHtml(), _meta: toolMeta }] }));

  return server;
}
