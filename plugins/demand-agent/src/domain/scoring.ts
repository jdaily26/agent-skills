import type { BusinessProfile, CommercialInterpretation, ConversationCandidate, DemandEvidence, DemandState, EconomicPotential, RecommendedAction, SignalScores, SignalType } from "./types.js";

const patterns = {
  recommendation: /\b(recommend|recommendation|suggest|best|what (?:do|would) you use|anyone use)\b/i,
  search: /\b(looking for|need\b|evaluating|shortlist|quote|trial|options?)\b/i,
  switching: /\b(switch|switching|leaving|alternatives?|replace|migrat(?:e|ing)|moving (?:from|off)|cancell?ing|renewal)\b/i,
  procurement: /\b(budget|under \$|per month|requirements?|must have|SSO|seats?|users?|RFP|procurement)\b/i,
  deadline: /\b(today|tonight|tomorrow|this week|this month|next month|this quarter|Q[1-4]|before (?:our|the)|at renewal)\b/i,
  pain: /\b(frustrat|hate|broken|expensive|overpay|doesn.t work|problem|pain|tired of|unusable|keep forgetting|wasting|takes? \d+ hours?)\b/i,
  workaround: /\b(manual(?:ly)?|spreadsheet|copy[ /-]?paste|every (?:day|week|month)|built (?:a|our) script|five tools|someone on the team|Gmail|Excel|Zapier|doing nothing)\b/i,
  changeEvent: /\b(hiring|funding|grew from|growth|layoffs?|launch|regulation|new team|new location|vendor shutdown|contract renewal|outage|technical failure)\b/i,
  academic: /\b(who founded|what is|definition|history of|school|homework|class presentation|just curious|research paper)\b/i,
  alreadySolved: /\b(already (?:bought|chose|purchased|signed)|went with|problem solved|no longer looking)\b/i,
  freeOnly: /\b(free only|must be free|zero budget|no budget)\b/i,
  solicitationBlocked: /\b(no self[ -]?promotion|no solicitation|vendors? do not reply)\b/i,
};

const clamp = (value: number) => Math.max(0, Math.min(100, Math.round(value)));
const sentenceWith = (text: string, regex: RegExp) => text.split(/(?<=[.!?])\s+|\n+/).find((sentence) => regex.test(sentence))?.trim().slice(0, 280);

export function calculateDemandScore(parts: Omit<SignalScores, "demandScore" | "expectedValue">): number {
  const economic = { unknown: 42, low: 30, moderate: 58, high: 78, strategic: 94 }[parts.economicPotential];
  return clamp(parts.fit * .2 + parts.intent * .19 + parts.pain * .11 + parts.urgency * .1 + parts.specificity * .1 + parts.switchingMomentum * .1 + parts.responsePermission * .08 + parts.reachability * .05 + economic * .03 + parts.confidence * .04);
}

export function calculateExpectedValue(parts: Pick<SignalScores, "fit" | "intent" | "urgency" | "responsePermission" | "economicPotential" | "confidence">): number {
  const economic = { unknown: .4, low: .25, moderate: .55, high: .8, strategic: 1 }[parts.economicPotential];
  return clamp(100 * (parts.intent / 100) * (parts.fit / 100) * Math.max(.2, parts.urgency / 100) * economic * (parts.responsePermission / 100) * (.5 + parts.confidence / 200));
}

export function opportunityHalfLifeHours(input: { text: string; state: DemandState; signalType: SignalType }): number {
  if (/\b(tonight|tomorrow|today|urgent|asap)\b/i.test(input.text)) return 12;
  if (input.state === "decision_imminent") return 168;
  if (input.state === "procurement") return 720;
  if (input.state === "switching" || input.state === "competitor_evaluation") return 720;
  if (input.signalType === "problem_pain" || input.state === "latent_friction") return 2_160;
  return 1_080;
}

export function applyTemporalDecay(score: number, ageHours: number, halfLifeHours: number): number {
  return clamp(score * Math.pow(.5, ageHours / Math.max(1, halfLifeHours)));
}

export function classifyDeterministically(candidate: ConversationCandidate, business: BusinessProfile, now = new Date()) {
  const original = `${candidate.title}\n${candidate.body}`;
  const text = original.toLowerCase();
  const productTerms = [business.name, business.category, ...business.painPoints, ...business.jobsToBeDone, ...business.desiredOutcomes, ...business.substitutes]
    .filter(Boolean).flatMap((term) => term!.toLowerCase().split(/\W+/)).filter((term) => term.length > 3);
  const relevantHits = new Set(productTerms.filter((term) => text.includes(term))).size;
  const competitor = business.competitors.find((name) => text.includes(name.toLowerCase()));
  const substitute = business.substitutes.find((name) => text.includes(name.toLowerCase()));
  const hit = Object.fromEntries(Object.entries(patterns).map(([key, regex]) => [key, regex.test(original)])) as Record<keyof typeof patterns, boolean>;
  const ageHours = Math.max(0, (now.getTime() - new Date(candidate.publishedAt).getTime()) / 3_600_000);
  const negativeEvidence = [hit.academic ? "The context appears informational or academic." : null, hit.alreadySolved ? "The author appears to have already selected a solution." : null, hit.freeOnly && business.pricingContext && !/free/i.test(business.pricingContext) ? "The stated budget conflicts with the business pricing." : null, hit.solicitationBlocked ? "The conversation explicitly discourages solicitation." : null].filter((item): item is string => Boolean(item));

  let demandState: DemandState = "problem_aware";
  const explicitDeparture = /\b(switch(?:ing)?|leaving|cancell?ing|migrat(?:e|ing)|moving (?:from|off))\b/i.test(original);
  if (hit.procurement && /\b(RFP|requirements?|must have|SSO|seats?|users?)\b/i.test(original)) demandState = "procurement";
  else if (hit.deadline && (hit.search || explicitDeparture)) demandState = "decision_imminent";
  else if (competitor && /\b(alternatives?|vs\.?|compare|comparison|better than)\b/i.test(original)) demandState = "competitor_evaluation";
  else if (hit.procurement) demandState = "procurement";
  else if (hit.switching) demandState = "switching";
  else if (competitor && /\b(vs\.?|compare|comparison|better than)\b/i.test(original)) demandState = "competitor_evaluation";
  else if (hit.search || hit.recommendation) demandState = competitor ? "competitor_evaluation" : "category_search";
  else if (/\b(how (?:are|do)|ways? to|solution)\b/i.test(original)) demandState = "solution_curious";
  else if (hit.workaround) demandState = "latent_friction";

  const stateConfidence = clamp(50 + [hit.search, hit.switching, hit.procurement, hit.deadline, hit.workaround].filter(Boolean).length * 9 - negativeEvidence.length * 5);
  const fit = clamp(26 + relevantHits * 15 + (competitor || substitute ? 12 : 0) - (hit.academic ? 20 : 0));
  const pain = clamp(18 + (hit.pain ? 42 : 0) + (hit.workaround ? 20 : 0) + (hit.changeEvent ? 8 : 0));
  const intent = clamp(14 + (hit.search ? 36 : 0) + (hit.recommendation ? 18 : 0) + (hit.switching ? 30 : 0) + (hit.procurement ? 16 : 0) - negativeEvidence.length * 22);
  const urgency = clamp(18 + (hit.deadline ? 48 : 0) + (hit.changeEvent ? 18 : 0) + (demandState === "decision_imminent" ? 18 : 0));
  const specificity = clamp(18 + (hit.procurement ? 32 : 0) + (hit.deadline ? 18 : 0) + (/\b\d+ (?:people|employees|users|agents|hours)\b/i.test(original) ? 20 : 0) + (/\$\d|budget/i.test(original) ? 18 : 0));
  const switchingMomentum = clamp(8 + (hit.switching ? 65 : 0) + (competitor || substitute ? 12 : 0) + (hit.deadline ? 12 : 0));
  const responsePermission = clamp(35 + (hit.recommendation || original.includes("?") ? 38 : hit.search ? 30 : 0) - (hit.solicitationBlocked ? 70 : 0) - (hit.alreadySolved ? 30 : 0));
  const reachability = clamp(candidate.canonicalUrl ? 76 : 25);
  const economicPotential: EconomicPotential = /\b(enterprise|\d{2,} (?:employees|users|agents)|\$\d{4,}|annual contract|RFP)\b/i.test(original) ? "high" : /\b(agency|team|business|company|\$\d{2,}|per month)\b/i.test(original) ? "moderate" : /\b(personal|hobby|school|free only)\b/i.test(original) ? "low" : "unknown";
  const confidence = clamp(44 + relevantHits * 7 + [hit.search, hit.switching, hit.procurement, hit.deadline, hit.workaround, hit.pain].filter(Boolean).length * 6);
  const signalType: SignalType = hit.switching && competitor ? "competitor_alternative" : hit.switching ? "migration_intent" : hit.pain && competitor ? "competitor_complaint" : hit.search ? "active_product_search" : hit.recommendation ? "recommendation_request" : hit.workaround || hit.pain ? "problem_pain" : "low_intent_informational";
  const halfLife = opportunityHalfLifeHours({ text: original, state: demandState, signalType });
  const threadStatus = typeof candidate.metadata?.threadStatus === "string" ? candidate.metadata.threadStatus : "unknown";
  const threadUnavailable = ["closed", "resolved", "deleted", "removed"].includes(threadStatus);
  const freshnessUnverified = candidate.metadata?.retrievalMode === "browser_assisted" && candidate.metadata?.canonicalFreshnessVerified !== true;
  const staleForOutreach = ageHours > halfLife;
  if (threadUnavailable) negativeEvidence.push(`The canonical conversation is ${threadStatus} and is not open for outreach.`);
  if (freshnessUnverified) negativeEvidence.push("The canonical publication date and thread status were not freshly verified.");
  if (staleForOutreach) negativeEvidence.push("The conversation is older than its state-specific outreach window.");
  const preDecay = { fit, pain, intent, urgency, specificity, switchingMomentum, responsePermission, reachability, economicPotential, confidence, opportunityHalfLifeHours: halfLife };
  const stateBoost = demandState === "decision_imminent" ? 10 : demandState === "procurement" ? 14 : demandState === "competitor_evaluation" || demandState === "switching" ? 8 : demandState === "latent_friction" ? 7 : 0;
  const counterEvidencePenalty = negativeEvidence.length * 14;
  const scores: SignalScores = { ...preDecay, demandScore: applyTemporalDecay(clamp(calculateDemandScore(preDecay) + stateBoost - counterEvidencePenalty), ageHours, halfLife), expectedValue: applyTemporalDecay(calculateExpectedValue(preDecay), ageHours, halfLife) };

  const workaroundExcerpt = sentenceWith(original, patterns.workaround);
  const painExcerpt = sentenceWith(original, patterns.pain);
  const intentExcerpt = sentenceWith(original, new RegExp(`${patterns.search.source}|${patterns.switching.source}`, "i"));
  const deadlineExcerpt = sentenceWith(original, patterns.deadline);
  const evidence: DemandEvidence[] = [];
  if (painExcerpt) evidence.push({ dimension: "pain", excerpt: painExcerpt, inference: "The person describes concrete friction or cost." });
  if (intentExcerpt) evidence.push({ dimension: "intent", excerpt: intentExcerpt, inference: "The person signals a desire to change or evaluate options." });
  if (deadlineExcerpt) evidence.push({ dimension: "urgency", excerpt: deadlineExcerpt, inference: "The person states a decision or action window." });
  if (workaroundExcerpt) evidence.push({ dimension: "workaround", excerpt: workaroundExcerpt, inference: "The current workaround suggests latent demand for a better outcome." });
  evidence.push(...negativeEvidence.map((inference) => ({ dimension: "negative" as const, excerpt: sentenceWith(original, patterns.academic) ?? sentenceWith(original, patterns.alreadySolved) ?? original.slice(0, 180), inference })));

  const interpretation: CommercialInterpretation = {
    need: hit.workaround ? "Reduce a repeated manual workflow" : hit.switching ? `Replace ${competitor ?? substitute ?? "the current solution"}` : hit.search || hit.recommendation ? `Evaluate a ${business.category ?? "relevant solution"}` : "Resolve the stated operational friction",
    desiredOutcome: business.desiredOutcomes.find((outcome) => text.includes(outcome.toLowerCase())) ?? (hit.workaround ? "Complete the workflow with less manual effort" : undefined),
    currentWorkaround: workaroundExcerpt ? (substitute ?? workaroundExcerpt) : competitor,
    workaroundCost: /\b\d+ hours?\b/i.exec(original)?.[0],
    likelySolutionCategory: business.category,
    changeEvent: sentenceWith(original, patterns.changeEvent),
    statedTimeline: deadlineExcerpt,
    statedBudget: /(?:under|about|budget(?: is| of)?|pay(?:ing)?)\s*\$[\d,]+(?:\/month| per month)?/i.exec(original)?.[0],
    statedCompanySize: /\b\d+[- ]person|\b\d+ (?:people|employees|users|agents)\b/i.exec(original)?.[0],
  };
  const risks = [...negativeEvidence, fit < 55 ? "Business fit is not well established by the available text." : null, confidence < 65 ? "The available context is incomplete." : null].filter((item): item is string => Boolean(item));
  let recommendedAction: RecommendedAction = "observe";
  if (negativeEvidence.length || threadUnavailable || freshnessUnverified || staleForOutreach || responsePermission < 35 || (halfLife <= 24 && scores.demandScore < 20)) recommendedAction = "do_not_engage";
  else if (demandState === "procurement") recommendedAction = "research";
  else if (scores.demandScore >= 75 && responsePermission >= 65) recommendedAction = "respond_now";
  else if (scores.expectedValue >= 30 && specificity < 60) recommendedAction = "research";
  else if (demandState === "latent_friction") recommendedAction = "product_insight";
  else if (scores.demandScore >= 60) recommendedAction = "save_for_later";
  const reasons = [hit.switching ? "Active displacement from an incumbent or workaround." : null, hit.search || hit.recommendation ? "The person is seeking options or advice." : null, hit.workaround ? "A repeated workaround exposes unmet demand before category search." : null, hit.deadline ? "A stated timeline makes the opportunity time-sensitive." : null, fit >= 70 ? "The need overlaps the confirmed Business Model." : null].filter((item): item is string => Boolean(item)).slice(0, 5);
  const uncertainties = [!interpretation.statedBudget ? "Budget is unknown." : null, !interpretation.statedCompanySize ? "Customer size is unknown." : null, stateConfidence < 70 ? "Buyer state is inferred from limited context." : null].filter((item): item is string => Boolean(item));
  return { signalType, demandState, stateConfidence, scores, interpretation, evidence, reasons, uncertainties, risks, negativeEvidence, recommendedAction };
}
