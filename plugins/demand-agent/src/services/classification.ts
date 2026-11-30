import OpenAI from "openai";
import { z } from "zod";
import { applyTemporalDecay, calculateDemandScore, calculateExpectedValue, classifyDeterministically, opportunityHalfLifeHours } from "../domain/scoring.js";
import { demandStates } from "../domain/types.js";
import type { BusinessProfile, ConversationCandidate, DemandEvidence, EconomicPotential, RecommendedAction } from "../domain/types.js";

const schema = z.object({
  demandState: z.enum(demandStates), stateConfidence: z.number().min(0).max(100),
  need: z.string(), desiredOutcome: z.string(), currentWorkaround: z.string(), workaroundCost: z.string(), changeEvent: z.string(), statedTimeline: z.string(), statedBudget: z.string(), statedCompanySize: z.string(),
  evidence: z.array(z.object({ dimension: z.enum(["pain","intent","urgency","switching","fit","workaround","change_event","negative"]), excerpt: z.string(), inference: z.string() })).max(8),
  risks: z.array(z.string()).max(6), uncertainties: z.array(z.string()).max(6), negativeEvidence: z.array(z.string()).max(6),
  recommendedAction: z.enum(["respond_now","observe","save_for_later","research","do_not_engage","product_insight"]),
  scores: z.object({ fit: z.number().min(0).max(100), pain: z.number().min(0).max(100), intent: z.number().min(0).max(100), urgency: z.number().min(0).max(100), specificity: z.number().min(0).max(100), switchingMomentum: z.number().min(0).max(100), responsePermission: z.number().min(0).max(100), reachability: z.number().min(0).max(100), economicPotential: z.enum(["low","moderate","high","strategic","unknown"]), confidence: z.number().min(0).max(100) }),
});

export async function classifyCandidate(candidate: ConversationCandidate, business: BusinessProfile) {
  const deterministic = classifyDeterministically(candidate, business);
  if (!process.env.OPENAI_API_KEY || deterministic.scores.demandScore < 45) return { ...deterministic, modelVersion: "deterministic-v2", usage: null };
  const client = new OpenAI({ apiKey: process.env.OPENAI_API_KEY });
  const model = process.env.OPENAI_CLASSIFIER_MODEL ?? "gpt-5-mini";
  try {
    const response = await client.responses.create({
      model,
      input: `Classify this public commercial-demand signal. Preserve only concise evidence, never hidden reasoning. Apply negative evidence. Business Model: ${JSON.stringify({ product: business.productDescription, category: business.category, idealCustomer: business.idealCustomer, jobs: business.jobsToBeDone, pains: business.painPoints, outcomes: business.desiredOutcomes, competitors: business.competitors, substitutes: business.substitutes, exclusions: business.nonCustomerAttributes })}\nConversation: ${JSON.stringify(candidate)}`,
      text: { format: { type: "json_schema", name: "commercial_signal", strict: true, schema: { type: "object", additionalProperties: false, required: ["demandState","stateConfidence","need","desiredOutcome","currentWorkaround","workaroundCost","changeEvent","statedTimeline","statedBudget","statedCompanySize","evidence","risks","uncertainties","negativeEvidence","recommendedAction","scores"], properties: { demandState: { type: "string", enum: [...demandStates] }, stateConfidence: { type: "number" }, need: { type: "string" }, desiredOutcome: { type: "string" }, currentWorkaround: { type: "string" }, workaroundCost: { type: "string" }, changeEvent: { type: "string" }, statedTimeline: { type: "string" }, statedBudget: { type: "string" }, statedCompanySize: { type: "string" }, evidence: { type: "array", items: { type: "object", additionalProperties: false, required: ["dimension","excerpt","inference"], properties: { dimension: { type: "string", enum: ["pain","intent","urgency","switching","fit","workaround","change_event","negative"] }, excerpt: { type: "string" }, inference: { type: "string" } } } }, risks: { type: "array", items: { type: "string" } }, uncertainties: { type: "array", items: { type: "string" } }, negativeEvidence: { type: "array", items: { type: "string" } }, recommendedAction: { type: "string", enum: ["respond_now","observe","save_for_later","research","do_not_engage","product_insight"] }, scores: { type: "object", additionalProperties: false, required: ["fit","pain","intent","urgency","specificity","switchingMomentum","responsePermission","reachability","economicPotential","confidence"], properties: { fit: { type: "number" }, pain: { type: "number" }, intent: { type: "number" }, urgency: { type: "number" }, specificity: { type: "number" }, switchingMomentum: { type: "number" }, responsePermission: { type: "number" }, reachability: { type: "number" }, economicPotential: { type: "string", enum: ["low","moderate","high","strategic","unknown"] }, confidence: { type: "number" } } } } } } },
    });
    const parsed = schema.parse(JSON.parse(response.output_text));
    const halfLife = opportunityHalfLifeHours({ text: `${candidate.title}\n${candidate.body}`, state: parsed.demandState, signalType: deterministic.signalType });
    const ageHours = Math.max(0, (Date.now() - new Date(candidate.publishedAt).getTime()) / 3_600_000);
    const parts = { ...parsed.scores, economicPotential: parsed.scores.economicPotential as EconomicPotential, opportunityHalfLifeHours: halfLife };
    const scores = { ...parts, demandScore: applyTemporalDecay(calculateDemandScore(parts), ageHours, halfLife), expectedValue: applyTemporalDecay(calculateExpectedValue(parts), ageHours, halfLife) };
    return { ...deterministic, demandState: parsed.demandState, stateConfidence: parsed.stateConfidence, scores, interpretation: { need: parsed.need, desiredOutcome: parsed.desiredOutcome || undefined, currentWorkaround: parsed.currentWorkaround || undefined, workaroundCost: parsed.workaroundCost || undefined, changeEvent: parsed.changeEvent || undefined, statedTimeline: parsed.statedTimeline || undefined, statedBudget: parsed.statedBudget || undefined, statedCompanySize: parsed.statedCompanySize || undefined, likelySolutionCategory: business.category }, evidence: parsed.evidence as DemandEvidence[], risks: parsed.risks, uncertainties: parsed.uncertainties, negativeEvidence: parsed.negativeEvidence, recommendedAction: parsed.recommendedAction as RecommendedAction, modelVersion: model, usage: response.usage ?? null };
  } catch {
    return { ...deterministic, modelVersion: "deterministic-v2-fallback", usage: null };
  }
}
