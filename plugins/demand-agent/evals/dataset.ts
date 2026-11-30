import type { BusinessProfile, DemandState, RecommendedAction } from "../src/domain/types.js";

export interface LabeledExample { id: string; industry: string; title: string; body: string; ageHours: number; expectedState: DemandState; minScore: number; maxScore: number; expectedAction: RecommendedAction; }

const industries = [
  ["crm", "CRM for agencies", ["HubSpot", "Salesforce"], ["track leads", "manual follow-up"], ["spreadsheets", "manual work"]],
  ["bookkeeping", "AI bookkeeping for small businesses", ["QuickBooks", "Xero"], ["reconcile transactions", "monthly close"], ["spreadsheets", "outsourced bookkeeper"]],
  ["email", "email automation", ["Mailchimp", "Klaviyo"], ["automate follow-ups", "deliver campaigns"], ["manual Gmail", "spreadsheets"]],
  ["recruiting", "recruiting operations", ["Greenhouse", "Lever"], ["screen candidates", "schedule interviews"], ["spreadsheets", "an employee"]],
  ["security", "cloud security monitoring", ["Wiz", "Orca"], ["find misconfigurations", "prepare audits"], ["internal scripts", "manual reviews"]],
  ["video", "product video creation", ["Synthesia", "HeyGen"], ["create product videos", "localize ads"], ["an agency", "manual editing"]],
  ["analytics", "product analytics", ["Mixpanel", "Amplitude"], ["understand retention", "track funnels"], ["spreadsheets", "SQL scripts"]],
  ["support", "customer support automation", ["Zendesk", "Intercom"], ["resolve tickets", "triage support"], ["shared inbox", "manual tagging"]],
  ["legal", "contract review software", ["Ironclad", "DocuSign"], ["review contracts", "track renewals"], ["outside counsel", "spreadsheets"]],
  ["local", "commercial photography", ["Thumbtack", "Upwork"], ["photograph events", "shoot product images"], ["staff member", "doing nothing"]],
] as const;

const scenarios = [
  { key: "history", title: (c:string) => `Who founded ${c}?`, body: "This is for a school presentation.", state: "problem_aware", min: 0, max: 30, action: "do_not_engage", age: 2 },
  { key: "price-question", title: (c:string) => `Is ${c} expensive?`, body: "Just curious about how the category works.", state: "problem_aware", min: 10, max: 55, action: "do_not_engage", age: 3 },
  { key: "alternatives", title: (c:string) => `${c} is getting expensive. What are alternatives?`, body: "Our small team needs something simpler.", state: "competitor_evaluation", min: 60, max: 95, action: "save_for_later", age: 1 },
  { key: "cancel", title: (c:string) => `We're cancelling ${c} next month`, body: "Need a replacement for 12 people under $500/month and we're choosing this week.", state: "decision_imminent", min: 80, max: 100, action: "respond_now", age: .5 },
  { key: "latent", title: (c:string) => `Every Friday two employees spend six hours avoiding ${c}`, body: "They manually copy numbers into a spreadsheet and keep missing deadlines.", state: "latent_friction", min: 40, max: 80, action: "product_insight", age: 8 },
  { key: "already-solved", title: (c:string) => `Alternatives to ${c}`, body: "Update: we already bought another product and are no longer looking.", state: "competitor_evaluation", min: 0, max: 55, action: "do_not_engage", age: 24 },
  { key: "procurement", title: (c:string) => `RFP: replacing ${c}, need SSO and 80 seats`, body: "Budget is $20,000 annually. Must launch this quarter.", state: "procurement", min: 65, max: 100, action: "research", age: 2 },
  { key: "no-promo", title: (c:string) => `How do teams replace ${c}?`, body: "We need options, but vendors do not reply and no self-promotion.", state: "switching", min: 20, max: 75, action: "do_not_engage", age: 2 },
  { key: "old-urgent", title: (c:string) => `Need ${c} tonight`, body: "Paid event in Los Angeles. Please send availability.", state: "decision_imminent", min: 0, max: 35, action: "do_not_engage", age: 168 },
  { key: "future-research", title: (c:string) => `Researching replacements for ${c} in Q4`, body: "We're comparing requirements for 30 users before renewal.", state: "procurement", min: 55, max: 95, action: "research", age: 168 },
] as const;

export const evaluationDataset: LabeledExample[] = industries.flatMap(([industry, category, competitors]) => scenarios.map((scenario) => ({ id: `${industry}-${scenario.key}`, industry, title: scenario.title(competitors[0]), body: `${scenario.body} Category context: ${category}.`, ageHours: scenario.age, expectedState: scenario.state as DemandState, minScore: scenario.min, maxScore: scenario.max, expectedAction: scenario.action as RecommendedAction })));

export function businessForIndustry(industry: string): BusinessProfile {
  const [key, category, competitors, jobs, substitutes] = industries.find(([candidate]) => candidate === industry) ?? industries[0];
  return { id: `business-${key}`, workspaceId: "eval", name: `Eval ${key}`, productDescription: category, category, idealCustomer: "Small and midsize businesses", painPoints: [...jobs], negativeSignals: ["school", "free only"], competitors: [...competitors], services: [], jobsToBeDone: [...jobs], desiredOutcomes: jobs.map((job) => `Improve ${job}`), switchingTriggers: ["price increase", "renewal", "growth"], substitutes: [...substitutes], buyingObjections: ["price", "migration"], pricingContext: "Paid business product", targetGeographies: [], idealCustomerAttributes: ["business buyer"], nonCustomerAttributes: ["students", "personal hobby"], customerMaturity: "Uses an existing workaround" };
}
