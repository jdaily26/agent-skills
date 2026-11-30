export type PlanKey = "free" | "pro" | "growth" | "agency";
export type MeteredAction =
  | "monitored_search"
  | "conversation_processed"
  | "ai_classification"
  | "response_draft"
  | "competitor_analysis";

export interface Entitlements {
  plan: PlanKey;
  limits: Record<MeteredAction | "monitors" | "products", number>;
  features: string[];
}

export const ENTITLEMENTS: Record<PlanKey, Entitlements> = {
  free: {
    plan: "free",
    limits: { monitored_search: 30, conversation_processed: 500, ai_classification: 100, response_draft: 5, competitor_analysis: 2, monitors: 3, products: 1 },
    features: ["reddit", "public_web", "demand_inbox"],
  },
  pro: {
    plan: "pro",
    limits: { monitored_search: 300, conversation_processed: 5_000, ai_classification: 2_000, response_draft: 100, competitor_analysis: 50, monitors: 20, products: 3 },
    features: ["reddit", "public_web", "demand_inbox", "drafts", "analytics", "plugin_access"],
  },
  growth: {
    plan: "growth",
    limits: { monitored_search: 1_500, conversation_processed: 30_000, ai_classification: 12_000, response_draft: 500, competitor_analysis: 250, monitors: 100, products: 10 },
    features: ["reddit", "public_web", "demand_inbox", "drafts", "analytics", "plugin_access", "hourly_monitoring"],
  },
  agency: {
    plan: "agency",
    limits: { monitored_search: 10_000, conversation_processed: 250_000, ai_classification: 100_000, response_draft: 5_000, competitor_analysis: 2_000, monitors: 500, products: 100 },
    features: ["reddit", "public_web", "demand_inbox", "drafts", "analytics", "plugin_access", "hourly_monitoring", "multi_workspace"],
  },
};

export function checkEntitlement(plan: PlanKey, action: MeteredAction, used: number) {
  const limit = ENTITLEMENTS[plan].limits[action];
  return {
    allowed: used < limit,
    used,
    limit,
    remaining: Math.max(0, limit - used),
    upgradeRequired: used >= limit,
  };
}
