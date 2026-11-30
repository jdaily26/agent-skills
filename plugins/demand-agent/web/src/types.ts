export type Status = "new" | "reviewing" | "saved" | "responded" | "converted" | "dismissed";
export interface Opportunity {
  id: string; source: string; canonicalUrl: string; title: string; body: string; community?: string; publishedAt: string;
  signalType: string; demandState: string; stateConfidence: number; competitorMentioned?: string; status: Status; reasons: string[]; uncertainties: string[]; risks: string[]; recommendedAction: string; isDemo?: boolean;
  interpretation: { need: string; desiredOutcome?: string; currentWorkaround?: string; workaroundCost?: string; changeEvent?: string; statedTimeline?: string; statedBudget?: string; statedCompanySize?: string };
  evidence: Array<{ dimension: string; excerpt: string; inference: string }>;
  scores: { fit: number; pain: number; intent: number; urgency: number; specificity: number; switchingMomentum: number; responsePermission: number; reachability: number; economicPotential: string; confidence: number; demandScore: number; expectedValue: number; opportunityHalfLifeHours: number };
}
export interface ToolOutput {
  view?: "inbox" | "detail" | "analytics" | "onboarding" | "error";
  state?: string;
  message?: string;
  browserFallback?: {
    mode: "browser_assisted";
    accountRequired: boolean;
    mayUseExistingSession: boolean;
    readOnly: boolean;
    preferredSource: "reddit";
    searchUrl: string;
    queries: string[];
    nextTool: "ingest_browser_candidates";
  };
  business?: { name: string; productDescription: string; idealCustomer: string; jobsToBeDone?: string[]; desiredOutcomes?: string[]; substitutes?: string[] } | null;
  opportunities?: Opportunity[];
  opportunity?: Opportunity;
  monitors?: Array<{ id: string; name: string; query: string; enabled: boolean }>;
  analytics?: { totals: Record<string, number>; demandOverTime: Array<{ date: string; count: number }>; sources: Array<{ source: string; count: number }>; competitors: Array<{ competitor: string; total: number; pain: Record<string, number> }> };
  generatedAt?: string;
}

declare global {
  interface Window {
    openai?: {
      toolOutput?: ToolOutput;
      theme?: "light" | "dark";
      displayMode?: "inline" | "pip" | "fullscreen";
      widgetState?: Record<string, unknown>;
      setWidgetState?: (state: Record<string, unknown>) => void;
      callTool?: (name: string, args: Record<string, unknown>) => Promise<{ structuredContent?: ToolOutput }>;
      openExternal?: (input: { href: string }) => Promise<void>;
      requestDisplayMode?: (input: { mode: "inline" | "pip" | "fullscreen" }) => Promise<{ mode?: string }>;
      sendFollowUpMessage?: (input: { prompt: string }) => Promise<void>;
    };
  }
}
