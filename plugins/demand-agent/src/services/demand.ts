import { randomUUID } from "node:crypto";
import { contentHash, deduplicate, normalizeCanonicalUrl } from "../domain/dedupe.js";
import { checkEntitlement } from "../domain/entitlements.js";
import { classifyCandidate } from "./classification.js";
import { buildDemandVocabularyGraph, generateSearchHypotheses } from "../domain/vocabulary.js";
import { rankAndDiversify } from "../domain/ranking.js";
import type { BusinessProfile, ConversationCandidate, Opportunity, UserContext } from "../domain/types.js";
import type { SourceAdapter } from "../adapters/source.js";
import type { Repository } from "./repository.js";

export class DemandService {
  constructor(private readonly repository: Repository, private readonly adapters: SourceAdapter[]) {}

  private async classifyAndStore(
    context: UserContext,
    business: BusinessProfile,
    candidatesInput: ConversationCandidate[],
    candidateContext: Map<string, { conceptId?: string; query: string }>,
    input: { limit?: number; minimumScore?: number },
  ) {
    const candidates = deduplicate(candidatesInput);
    const now = new Date().toISOString();
    const opportunities: Opportunity[] = await Promise.all(candidates.map(async (candidate) => {
      const classification = await classifyCandidate(candidate, business);
      const competitorMentioned = business.competitors.find((name) => `${candidate.title} ${candidate.body}`.toLowerCase().includes(name.toLowerCase()));
      const provenance = candidateContext.get(`${candidate.source}:${candidate.sourceId}`);
      return { ...candidate, id: randomUUID(), workspaceId: context.workspaceId, businessId: business.id, canonicalUrl: normalizeCanonicalUrl(candidate.canonicalUrl), signalType: classification.signalType, demandState: classification.demandState, stateConfidence: classification.stateConfidence, scores: classification.scores, interpretation: classification.interpretation, evidence: classification.evidence, reasons: classification.reasons, uncertainties: classification.uncertainties, risks: classification.risks, recommendedAction: classification.recommendedAction, negativeEvidence: classification.negativeEvidence, competitorMentioned, status: "new", firstSeenAt: now, lastSeenAt: now, fetchedAt: now, contentHash: contentHash(candidate), retrievalConceptId: provenance?.conceptId, retrievalQuery: provenance?.query, classificationVersion: "commercial-state-v1", modelVersion: classification.modelVersion, scoringModelVersion: "demand-score-v2" };
    }));
    const eligible = opportunities.filter((item) => item.scores.demandScore >= (input.minimumScore ?? 0));
    const ranked = rankAndDiversify(eligible, input.limit ?? 10);
    await this.repository.upsertOpportunities(context, ranked);
    await this.repository.recordUsage(context, "monitored_search");
    await this.repository.recordUsage(context, "conversation_processed", candidates.length);
    return { candidates, ranked };
  }

  async search(context: UserContext, input: { query: string; sources?: string[]; limit?: number; minimumScore?: number }) {
    const business = await this.repository.getBusiness(context);
    if (!business) return { state: "onboarding_required" as const, message: "Tell Spot Buying Signals about your business before searching.", opportunities: [] };
    if (!business.confirmedAt) return { state: "confirmation_required" as const, message: "Confirm the Business Model before live sensing so Spot Buying Signals does not search from unverified assumptions.", opportunities: [] };
    const plan = await this.repository.getPlan(context);
    const used = await this.repository.getUsage(context, "monitored_search", new Date().toISOString().slice(0, 7));
    const entitlement = checkEntitlement(plan, "monitored_search", used);
    if (!entitlement.allowed) return { state: "upgrade_required" as const, message: "Your monthly search allowance is used. Existing opportunities are still available.", entitlement, opportunities: [] };

    let graph = await this.repository.getConceptGraph(context, business.id);
    if (!graph) { graph = buildDemandVocabularyGraph(business); await this.repository.replaceConceptGraph(context, business.id, graph); }
    const hypotheses = generateSearchHypotheses(graph, input.query, 6);
    const selected = this.adapters.filter((adapter) => adapter.enabled && (!input.sources?.length || input.sources.includes(adapter.id)));
    if (!selected.length) return {
      state: "browser_search_required" as const,
      message: "No source API is configured. Continue with a read-only computer-browser search; Reddit credentials are not required and demo data must not be substituted.",
      opportunities: [],
      hypotheses,
      browserFallback: {
        mode: "browser_assisted" as const,
        accountRequired: false,
        mayUseExistingSession: true,
        readOnly: true,
        preferredSource: "reddit" as const,
        searchUrl: `https://www.reddit.com/search/?q=${encodeURIComponent(input.query)}&sort=new`,
        queries: hypotheses.map((hypothesis) => hypothesis.query),
        nextTool: "ingest_browser_candidates" as const,
        requiredFields: ["canonicalUrl", "title", "body", "publishedAt", "publishedAtLabel", "observedAt", "canonicalFreshnessVerified", "threadStatus"],
        prohibitedActions: ["reading cookies or session storage", "posting", "commenting", "voting", "messaging", "following"],
      },
    };

    const jobs = hypotheses.flatMap((hypothesis) => selected.map(async (adapter) => ({ hypothesis, candidates: await adapter.search({ query: hypothesis.query, limit: Math.max(8, Math.ceil((input.limit ?? 30) / hypotheses.length)) }) })));
    const settled = await Promise.allSettled(jobs);
    const candidateContext = new Map<string, { conceptId?: string; query: string }>();
    const candidates = deduplicate(settled.flatMap((result) => {
      if (result.status !== "fulfilled") return [];
      for (const candidate of result.value.candidates) candidateContext.set(`${candidate.source}:${candidate.sourceId}`, { conceptId: result.value.hypothesis.conceptId, query: result.value.hypothesis.query });
      return result.value.candidates;
    }));
    const { ranked } = await this.classifyAndStore(context, business, candidates, candidateContext, input);
    return { state: "ok" as const, message: `Found ${ranked.length} attention-worthy opportunities from ${candidates.length} conversations across ${hypotheses.length} search hypotheses.`, opportunities: ranked, hypotheses };
  }

  async ingestBrowserCandidates(context: UserContext, input: { query: string; candidates: ConversationCandidate[]; limit?: number; minimumScore?: number }) {
    const business = await this.repository.getBusiness(context);
    if (!business) return { state: "onboarding_required" as const, message: "Tell Spot Buying Signals about your business before importing browser evidence.", opportunities: [] };
    if (!business.confirmedAt) return { state: "confirmation_required" as const, message: "Confirm the Business Model before importing browser evidence.", opportunities: [] };
    const plan = await this.repository.getPlan(context);
    const used = await this.repository.getUsage(context, "monitored_search", new Date().toISOString().slice(0, 7));
    const entitlement = checkEntitlement(plan, "monitored_search", used);
    if (!entitlement.allowed) return { state: "upgrade_required" as const, message: "Your monthly search allowance is used. Existing opportunities are still available.", opportunities: [] };
    if (!input.candidates.length) return { state: "no_candidates" as const, message: "The browser search returned no public conversations to evaluate.", opportunities: [] };

    const candidateContext = new Map(input.candidates.map((candidate) => [
      `${candidate.source}:${candidate.sourceId}`,
      { query: input.query },
    ]));
    const { candidates, ranked } = await this.classifyAndStore(context, business, input.candidates, candidateContext, input);
    return {
      state: "ok" as const,
      message: `Evaluated ${candidates.length} browser-discovered public conversations and saved ${ranked.length} attention-worthy opportunities.`,
      opportunities: ranked,
      retrievalMode: "browser_assisted" as const,
    };
  }
}
