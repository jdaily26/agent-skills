export const signalTypes = [
  "recommendation_request",
  "competitor_complaint",
  "competitor_alternative",
  "active_product_search",
  "problem_pain",
  "buying_research",
  "feature_request",
  "migration_intent",
  "pricing_concern",
  "existing_customer_need",
  "industry_question",
  "low_intent_informational",
] as const;

export type SignalType = (typeof signalTypes)[number];
export type OpportunityStatus =
  | "new"
  | "reviewing"
  | "saved"
  | "responded"
  | "converted"
  | "dismissed";

export const demandStates = ["latent_friction", "problem_aware", "solution_curious", "category_search", "competitor_evaluation", "switching", "procurement", "decision_imminent"] as const;
export type DemandState = (typeof demandStates)[number];
export type RecommendedAction = "respond_now" | "observe" | "save_for_later" | "research" | "do_not_engage" | "product_insight";
export type EconomicPotential = "low" | "moderate" | "high" | "strategic" | "unknown";

export interface SignalScores {
  fit: number;
  pain: number;
  intent: number;
  urgency: number;
  specificity: number;
  switchingMomentum: number;
  responsePermission: number;
  reachability: number;
  economicPotential: EconomicPotential;
  confidence: number;
  demandScore: number;
  expectedValue: number;
  opportunityHalfLifeHours: number;
}

export interface DemandEvidence {
  dimension: "pain" | "intent" | "urgency" | "switching" | "fit" | "workaround" | "change_event" | "negative";
  excerpt: string;
  inference: string;
}

export interface CommercialInterpretation {
  need: string;
  desiredOutcome?: string;
  currentWorkaround?: string;
  workaroundCost?: string;
  likelySolutionCategory?: string;
  changeEvent?: string;
  statedTimeline?: string;
  statedBudget?: string;
  statedCompanySize?: string;
  targetGeography?: string;
}

export interface ConversationCandidate {
  source: "reddit" | "public_web" | "demo";
  sourceId: string;
  canonicalUrl: string;
  title: string;
  body: string;
  authorHandle?: string;
  community?: string;
  publishedAt: string;
  metadata?: Record<string, unknown>;
}

export interface BusinessProfile {
  id: string;
  workspaceId: string;
  name: string;
  website?: string;
  productDescription: string;
  category?: string;
  idealCustomer: string;
  painPoints: string[];
  negativeSignals: string[];
  competitors: string[];
  services: string[];
  jobsToBeDone: string[];
  desiredOutcomes: string[];
  switchingTriggers: string[];
  substitutes: string[];
  buyingObjections: string[];
  pricingContext?: string;
  targetGeographies: string[];
  customerMaturity?: string;
  idealCustomerAttributes: string[];
  nonCustomerAttributes: string[];
  confirmedAt?: string;
}

export interface Opportunity extends ConversationCandidate {
  id: string;
  workspaceId: string;
  businessId: string;
  signalType: SignalType;
  demandState: DemandState;
  stateConfidence: number;
  scores: SignalScores;
  interpretation: CommercialInterpretation;
  evidence: DemandEvidence[];
  reasons: string[];
  uncertainties: string[];
  risks: string[];
  recommendedAction: RecommendedAction;
  negativeEvidence: string[];
  retrievalConceptId?: string;
  retrievalQuery?: string;
  fetchedAt: string;
  classificationVersion: string;
  modelVersion: string;
  scoringModelVersion: string;
  detectedPain?: string;
  competitorMentioned?: string;
  status: OpportunityStatus;
  firstSeenAt: string;
  lastSeenAt: string;
  contentHash: string;
  isDemo?: boolean;
  conversionRevenueCents?: number;
}

export interface Monitor {
  id: string;
  workspaceId: string;
  businessId: string;
  name: string;
  query: string;
  sources: Array<"reddit" | "public_web">;
  frequency: "hourly" | "daily" | "weekly";
  minimumScore: number;
  attentionBudget: 5 | 10 | "all";
  enabled: boolean;
}

export type DemandConceptType = "product" | "job" | "pain" | "desired_outcome" | "competitor" | "substitute" | "workaround" | "buyer_phrase" | "switching_trigger";
export interface DemandConcept { id: string; workspaceId: string; businessId: string; type: DemandConceptType; label: string; source: "user" | "website" | "derived" | "confirmed"; confidence: number; }
export interface DemandConceptEdge { fromConceptId: string; toConceptId: string; relationship: "solves" | "causes" | "indicates" | "substitutes_for" | "competes_with" | "expresses" | "triggers"; weight: number; }

export interface UserContext {
  userId: string;
  workspaceId: string;
  role: "owner" | "admin" | "member" | "viewer";
}
