import { randomUUID } from "node:crypto";
import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import type { BusinessProfile, DemandConcept, DemandConceptEdge, Monitor, Opportunity, OpportunityStatus, UserContext } from "../domain/types.js";

export interface OpportunityFilters {
  status?: OpportunityStatus;
  minimumScore?: number;
  source?: "reddit" | "public_web" | "demo";
  limit?: number;
}

export interface Repository {
  getBusiness(context: UserContext): Promise<BusinessProfile | null>;
  upsertBusiness(context: UserContext, input: Omit<BusinessProfile, "id" | "workspaceId">): Promise<BusinessProfile>;
  confirmBusiness(context: UserContext, businessId: string): Promise<BusinessProfile>;
  listOpportunities(context: UserContext, filters?: OpportunityFilters): Promise<Opportunity[]>;
  getOpportunity(context: UserContext, id: string): Promise<Opportunity | null>;
  upsertOpportunities(context: UserContext, opportunities: Opportunity[]): Promise<void>;
  updateOpportunity(context: UserContext, id: string, patch: Partial<Pick<Opportunity, "status" | "conversionRevenueCents">>): Promise<Opportunity>;
  listMonitors(context: UserContext): Promise<Monitor[]>;
  upsertMonitor(context: UserContext, input: Omit<Monitor, "id" | "workspaceId"> & { id?: string }): Promise<Monitor>;
  getUsage(context: UserContext, action: string, periodStart: string): Promise<number>;
  recordUsage(context: UserContext, action: string, quantity?: number): Promise<void>;
  getPlan(context: UserContext): Promise<"free" | "pro" | "growth" | "agency">;
  getConceptGraph(context: UserContext, businessId: string): Promise<{ concepts: DemandConcept[]; edges: DemandConceptEdge[] } | null>;
  replaceConceptGraph(context: UserContext, businessId: string, graph: { concepts: DemandConcept[]; edges: DemandConceptEdge[] }): Promise<void>;
}

const demoBusiness: BusinessProfile = {
  id: "demo-business",
  workspaceId: "demo-workspace",
  name: "CampaignKit",
  website: "https://example.com",
  productDescription: "Simple email marketing and automation for small teams.",
  category: "email marketing",
  idealCustomer: "Small businesses and agencies that need email automation without enterprise complexity.",
  painPoints: ["email automation", "expensive email software", "campaign complexity"],
  negativeSignals: ["student project", "email template code"],
  competitors: ["Mailchimp", "HubSpot", "Klaviyo"],
  services: [],
  jobsToBeDone: ["send campaigns", "automate follow-ups", "segment contacts"],
  desiredOutcomes: ["launch campaigns faster", "reduce manual follow-up", "improve deliverability"],
  switchingTriggers: ["rising price", "unused complexity", "automation limits"],
  substitutes: ["spreadsheets", "manual Gmail", "Zapier"],
  buyingObjections: ["migration effort", "deliverability risk"],
  pricingContext: "Paid SaaS with a limited free tier",
  targetGeographies: [],
  customerMaturity: "Small teams with an existing list",
  idealCustomerAttributes: ["5–50 employees", "recurring email campaigns"],
  nonCustomerAttributes: ["academic research", "one-off personal use"],
  confirmedAt: new Date().toISOString(),
};

export class MemoryRepository implements Repository {
  private business = new Map<string, BusinessProfile>([["demo-workspace", demoBusiness]]);
  private opportunities = new Map<string, Opportunity>();
  private monitors = new Map<string, Monitor>();
  private usage = new Map<string, number>();
  private graphs = new Map<string, { concepts: DemandConcept[]; edges: DemandConceptEdge[] }>();

  async getBusiness(context: UserContext) { return this.business.get(context.workspaceId) ?? null; }
  async upsertBusiness(context: UserContext, input: Omit<BusinessProfile, "id" | "workspaceId">) {
    const prior = this.business.get(context.workspaceId);
    const value = { ...input, id: prior?.id ?? randomUUID(), workspaceId: context.workspaceId };
    this.business.set(context.workspaceId, value);
    return value;
  }
  async confirmBusiness(context: UserContext, businessId: string) {
    const business = await this.getBusiness(context);
    if (!business || business.id !== businessId) throw new Error("Business Model not found.");
    const confirmed = { ...business, confirmedAt: new Date().toISOString() };
    this.business.set(context.workspaceId, confirmed);
    return confirmed;
  }
  async listOpportunities(context: UserContext, filters: OpportunityFilters = {}) {
    return [...this.opportunities.values()]
      .filter((item) => item.workspaceId === context.workspaceId)
      .filter((item) => !filters.status || item.status === filters.status)
      .filter((item) => !filters.source || item.source === filters.source)
      .filter((item) => item.scores.demandScore >= (filters.minimumScore ?? 0))
      .sort((a, b) => b.scores.demandScore - a.scores.demandScore)
      .slice(0, filters.limit ?? 25);
  }
  async getOpportunity(context: UserContext, id: string) {
    const item = this.opportunities.get(id);
    return item?.workspaceId === context.workspaceId ? item : null;
  }
  async upsertOpportunities(context: UserContext, opportunities: Opportunity[]) {
    for (const item of opportunities) {
      if (item.workspaceId !== context.workspaceId) throw new Error("Workspace mismatch.");
      const duplicate = [...this.opportunities.values()].find((value) => value.workspaceId === context.workspaceId && (value.sourceId === item.sourceId || value.contentHash === item.contentHash));
      this.opportunities.set(duplicate?.id ?? item.id, duplicate ? { ...duplicate, ...item, id: duplicate.id, firstSeenAt: duplicate.firstSeenAt } : item);
    }
  }
  async updateOpportunity(context: UserContext, id: string, patch: Partial<Pick<Opportunity, "status" | "conversionRevenueCents">>) {
    const item = await this.getOpportunity(context, id);
    if (!item) throw new Error("Opportunity not found.");
    const updated = { ...item, ...patch };
    this.opportunities.set(id, updated);
    return updated;
  }
  async listMonitors(context: UserContext) { return [...this.monitors.values()].filter((item) => item.workspaceId === context.workspaceId); }
  async upsertMonitor(context: UserContext, input: Omit<Monitor, "id" | "workspaceId"> & { id?: string }) {
    const monitor = { ...input, id: input.id ?? randomUUID(), workspaceId: context.workspaceId };
    this.monitors.set(monitor.id, monitor);
    return monitor;
  }
  async getUsage(context: UserContext, action: string, periodStart: string) { return this.usage.get(`${context.workspaceId}:${action}:${periodStart}`) ?? 0; }
  async recordUsage(context: UserContext, action: string, quantity = 1) {
    const periodStart = new Date().toISOString().slice(0, 7);
    const key = `${context.workspaceId}:${action}:${periodStart}`;
    this.usage.set(key, (this.usage.get(key) ?? 0) + quantity);
  }
  async getPlan() { return "free" as const; }
  async getConceptGraph(context: UserContext, businessId: string) { return this.graphs.get(`${context.workspaceId}:${businessId}`) ?? null; }
  async replaceConceptGraph(context: UserContext, businessId: string, graph: { concepts: DemandConcept[]; edges: DemandConceptEdge[] }) { this.graphs.set(`${context.workspaceId}:${businessId}`, graph); }
}

export class SupabaseRepository implements Repository {
  constructor(private readonly db: SupabaseClient) {}
  private scope(context: UserContext) { return { workspace_id: context.workspaceId }; }
  async getBusiness(context: UserContext) {
    const { data, error } = await this.db.from("businesses").select("*, competitors(name)").match(this.scope(context)).limit(1).maybeSingle();
    if (error) throw error;
    return data ? mapBusiness(data) : null;
  }
  async upsertBusiness(context: UserContext, input: Omit<BusinessProfile, "id" | "workspaceId">) {
    const record = { workspace_id: context.workspaceId, name: input.name, website: input.website, product_description: input.productDescription, category: input.category, ideal_customer: input.idealCustomer, pain_points: input.painPoints, negative_signals: input.negativeSignals, services: input.services, jobs_to_be_done: input.jobsToBeDone, desired_outcomes: input.desiredOutcomes, switching_triggers: input.switchingTriggers, substitutes: input.substitutes, buying_objections: input.buyingObjections, pricing_context: input.pricingContext, target_geographies: input.targetGeographies, customer_maturity: input.customerMaturity, ideal_customer_attributes: input.idealCustomerAttributes, non_customer_attributes: input.nonCustomerAttributes, model_confirmed_at: null };
    const { data, error } = await this.db.from("businesses").upsert(record, { onConflict: "workspace_id" }).select().single();
    if (error) throw error;
    if (input.competitors.length) await this.db.from("competitors").upsert(input.competitors.map((name) => ({ workspace_id: context.workspaceId, business_id: data.id, name })), { onConflict: "business_id,name" });
    return { ...mapBusiness(data), competitors: input.competitors };
  }
  async confirmBusiness(context: UserContext, businessId: string) {
    const { data, error } = await this.db.from("businesses").update({ model_confirmed_at: new Date().toISOString() }).eq("workspace_id", context.workspaceId).eq("id", businessId).select("*, competitors(name)").single();
    if (error) throw error;
    return mapBusiness(data);
  }
  async listOpportunities(context: UserContext, filters: OpportunityFilters = {}) {
    let query = this.db.from("opportunities_view").select("*").eq("workspace_id", context.workspaceId).gte("demand_score", filters.minimumScore ?? 0).order("demand_score", { ascending: false }).limit(filters.limit ?? 25);
    if (filters.status) query = query.eq("status", filters.status);
    if (filters.source) query = query.eq("source", filters.source);
    const { data, error } = await query;
    if (error) throw error;
    return (data ?? []).map(mapOpportunity);
  }
  async getOpportunity(context: UserContext, id: string) {
    const { data, error } = await this.db.from("opportunities_view").select("*").eq("workspace_id", context.workspaceId).eq("id", id).maybeSingle();
    if (error) throw error;
    return data ? mapOpportunity(data) : null;
  }
  async upsertOpportunities(context: UserContext, opportunities: Opportunity[]) {
    for (const item of opportunities) {
      if (item.workspaceId !== context.workspaceId) throw new Error("Workspace mismatch.");
      const { data: conversation, error } = await this.db.from("conversations").upsert({ workspace_id: context.workspaceId, source: item.source, source_id: item.sourceId, canonical_url: item.canonicalUrl, title: item.title, body: item.body, author_handle: item.authorHandle, community: item.community, published_at: item.publishedAt, fetched_at: item.fetchedAt, content_hash: item.contentHash, first_seen_at: item.firstSeenAt, last_seen_at: item.lastSeenAt, source_metadata: item.metadata ?? {} }, { onConflict: "workspace_id,source,source_id" }).select("id").single();
      if (error) throw error;
      const { error: signalError } = await this.db.from("demand_signals").upsert({ id: item.id, workspace_id: context.workspaceId, business_id: item.businessId, conversation_id: conversation.id, signal_type: item.signalType, demand_state: item.demandState, state_confidence: item.stateConfidence, status: item.status, reasons: item.reasons, uncertainties: item.uncertainties, risks: item.risks, negative_evidence: item.negativeEvidence, interpretation: item.interpretation, evidence: item.evidence, recommended_action: item.recommendedAction, detected_pain: item.detectedPain, competitor_mentioned: item.competitorMentioned, fit_score: item.scores.fit, pain_score: item.scores.pain, intent_score: item.scores.intent, urgency_score: item.scores.urgency, specificity_score: item.scores.specificity, switching_momentum_score: item.scores.switchingMomentum, response_permission_score: item.scores.responsePermission, reachability_score: item.scores.reachability, economic_potential: item.scores.economicPotential, confidence_score: item.scores.confidence, demand_score: item.scores.demandScore, expected_value_score: item.scores.expectedValue, opportunity_half_life_hours: item.scores.opportunityHalfLifeHours, retrieval_concept_id: item.retrievalConceptId, retrieval_query: item.retrievalQuery, fetched_at: item.fetchedAt, classification_version: item.classificationVersion, model_version: item.modelVersion, scoring_model_version: item.scoringModelVersion }, { onConflict: "workspace_id,business_id,conversation_id" });
      if (signalError) throw signalError;
    }
  }
  async updateOpportunity(context: UserContext, id: string, patch: Partial<Pick<Opportunity, "status" | "conversionRevenueCents">>) {
    const record: Record<string, unknown> = {};
    if (patch.status) record.status = patch.status;
    if (patch.conversionRevenueCents !== undefined) record.conversion_revenue_cents = patch.conversionRevenueCents;
    const { error } = await this.db.from("demand_signals").update(record).eq("workspace_id", context.workspaceId).eq("id", id);
    if (error) throw error;
    const item = await this.getOpportunity(context, id);
    if (!item) throw new Error("Opportunity not found after update.");
    return item;
  }
  async listMonitors(context: UserContext) {
    const { data, error } = await this.db.from("monitors").select("*").eq("workspace_id", context.workspaceId);
    if (error) throw error;
    return (data ?? []).map(mapMonitor);
  }
  async upsertMonitor(context: UserContext, input: Omit<Monitor, "id" | "workspaceId"> & { id?: string }) {
    const { data, error } = await this.db.from("monitors").upsert({ id: input.id, workspace_id: context.workspaceId, business_id: input.businessId, name: input.name, query: input.query, sources: input.sources, frequency: input.frequency, minimum_score: input.minimumScore, attention_budget: input.attentionBudget, enabled: input.enabled }).select().single();
    if (error) throw error;
    return mapMonitor(data);
  }
  async getUsage(context: UserContext, action: string, periodStart: string) {
    const { data, error } = await this.db.from("usage_events").select("quantity").eq("workspace_id", context.workspaceId).eq("action", action).gte("created_at", `${periodStart}-01`);
    if (error) throw error;
    return (data ?? []).reduce((sum, event) => sum + event.quantity, 0);
  }
  async recordUsage(context: UserContext, action: string, quantity = 1) {
    const { error } = await this.db.from("usage_events").insert({ workspace_id: context.workspaceId, action, quantity });
    if (error) throw error;
  }
  async getPlan(context: UserContext) {
    const { data } = await this.db.from("subscriptions").select("plans(key)").eq("workspace_id", context.workspaceId).eq("status", "active").maybeSingle();
    const key = (data as any)?.plans?.key;
    return (["free", "pro", "growth", "agency"].includes(key) ? key : "free") as "free" | "pro" | "growth" | "agency";
  }
  async getConceptGraph(context: UserContext, businessId: string) {
    const { data: concepts, error } = await this.db.from("demand_concepts").select("*").eq("workspace_id", context.workspaceId).eq("business_id", businessId);
    if (error) throw error;
    if (!concepts?.length) return null;
    const ids = concepts.map((item) => item.id);
    const { data: edges, error: edgeError } = await this.db.from("demand_concept_edges").select("*").eq("workspace_id", context.workspaceId).in("from_concept_id", ids);
    if (edgeError) throw edgeError;
    return { concepts: concepts.map((item) => ({ id: item.id, workspaceId: item.workspace_id, businessId: item.business_id, type: item.type, label: item.label, source: item.source, confidence: item.confidence })), edges: (edges ?? []).map((item) => ({ fromConceptId: item.from_concept_id, toConceptId: item.to_concept_id, relationship: item.relationship, weight: item.weight })) } as { concepts: DemandConcept[]; edges: DemandConceptEdge[] };
  }
  async replaceConceptGraph(context: UserContext, businessId: string, graph: { concepts: DemandConcept[]; edges: DemandConceptEdge[] }) {
    await this.db.from("demand_concept_edges").delete().eq("workspace_id", context.workspaceId).eq("business_id", businessId);
    await this.db.from("demand_concepts").delete().eq("workspace_id", context.workspaceId).eq("business_id", businessId);
    const { error } = await this.db.from("demand_concepts").insert(graph.concepts.map((item) => ({ id: item.id, workspace_id: context.workspaceId, business_id: businessId, type: item.type, label: item.label, source: item.source, confidence: item.confidence })));
    if (error) throw error;
    if (graph.edges.length) {
      const { error: edgeError } = await this.db.from("demand_concept_edges").insert(graph.edges.map((item) => ({ workspace_id: context.workspaceId, business_id: businessId, from_concept_id: item.fromConceptId, to_concept_id: item.toConceptId, relationship: item.relationship, weight: item.weight })));
      if (edgeError) throw edgeError;
    }
  }
}

function mapBusiness(data: any): BusinessProfile {
  return { id: data.id, workspaceId: data.workspace_id, name: data.name, website: data.website, productDescription: data.product_description, category: data.category, idealCustomer: data.ideal_customer, painPoints: data.pain_points ?? [], negativeSignals: data.negative_signals ?? [], competitors: data.competitors?.map((value: any) => value.name) ?? [], services: data.services ?? [], jobsToBeDone: data.jobs_to_be_done ?? [], desiredOutcomes: data.desired_outcomes ?? [], switchingTriggers: data.switching_triggers ?? [], substitutes: data.substitutes ?? [], buyingObjections: data.buying_objections ?? [], pricingContext: data.pricing_context, targetGeographies: data.target_geographies ?? [], customerMaturity: data.customer_maturity, idealCustomerAttributes: data.ideal_customer_attributes ?? [], nonCustomerAttributes: data.non_customer_attributes ?? [], confirmedAt: data.model_confirmed_at ?? undefined };
}

function mapMonitor(data: any): Monitor {
  const attentionBudget = data.attention_budget === "all" ? "all" : Number(data.attention_budget) === 10 ? 10 : 5;
  return { id: data.id, workspaceId: data.workspace_id, businessId: data.business_id, name: data.name, query: data.query, sources: data.sources, frequency: data.frequency, minimumScore: data.minimum_score, attentionBudget, enabled: data.enabled };
}

function mapOpportunity(data: any): Opportunity {
  return { id: data.id, workspaceId: data.workspace_id, businessId: data.business_id, source: data.source, sourceId: data.source_id, canonicalUrl: data.canonical_url, title: data.title, body: data.body, authorHandle: data.author_handle, community: data.community, publishedAt: data.published_at, metadata: data.source_metadata, signalType: data.signal_type, demandState: data.demand_state ?? "problem_aware", stateConfidence: data.state_confidence ?? data.confidence_score, scores: { fit: data.fit_score ?? data.relevance_score, pain: data.pain_score ?? data.problem_intensity_score, intent: data.intent_score ?? data.purchase_intent_score, urgency: data.urgency_score ?? data.timing_score, specificity: data.specificity_score ?? 0, switchingMomentum: data.switching_momentum_score ?? 0, responsePermission: data.response_permission_score ?? data.response_opportunity_score, reachability: data.reachability_score ?? 0, economicPotential: data.economic_potential ?? "unknown", confidence: data.confidence_score, demandScore: data.demand_score, expectedValue: data.expected_value_score ?? 0, opportunityHalfLifeHours: data.opportunity_half_life_hours ?? 1080 }, interpretation: data.interpretation ?? { need: data.detected_pain ?? "Relevant need" }, evidence: data.evidence ?? [], reasons: data.reasons ?? [], uncertainties: data.uncertainties ?? [], risks: data.risks ?? [], recommendedAction: data.recommended_action ?? "observe", negativeEvidence: data.negative_evidence ?? [], detectedPain: data.detected_pain, competitorMentioned: data.competitor_mentioned, status: data.status, firstSeenAt: data.first_seen_at, lastSeenAt: data.last_seen_at, contentHash: data.content_hash, conversionRevenueCents: data.conversion_revenue_cents, fetchedAt: data.fetched_at ?? data.last_seen_at, classificationVersion: data.classification_version ?? "unknown", modelVersion: data.model_version ?? "deterministic", scoringModelVersion: data.scoring_model_version ?? "unknown", retrievalConceptId: data.retrieval_concept_id, retrievalQuery: data.retrieval_query };
}

export function createRepository(): Repository {
  if (process.env.SUPABASE_URL && process.env.SUPABASE_SERVICE_ROLE_KEY) {
    return new SupabaseRepository(createClient(process.env.SUPABASE_URL, process.env.SUPABASE_SERVICE_ROLE_KEY, { auth: { persistSession: false, autoRefreshToken: false } }));
  }
  return new MemoryRepository();
}
