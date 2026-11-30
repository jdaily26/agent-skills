import { randomUUID } from "node:crypto";
import type { BusinessProfile, DemandConcept, DemandConceptEdge } from "./types.js";

export interface DemandVocabularyGraph { concepts: DemandConcept[]; edges: DemandConceptEdge[]; }

export function buildDemandVocabularyGraph(business: BusinessProfile): DemandVocabularyGraph {
  const concepts: DemandConcept[] = [];
  const edges: DemandConceptEdge[] = [];
  const add = (type: DemandConcept["type"], label: string, confidence = 90) => {
    const existing = concepts.find((concept) => concept.type === type && concept.label.toLowerCase() === label.toLowerCase());
    if (existing) return existing;
    const concept = { id: randomUUID(), workspaceId: business.workspaceId, businessId: business.id, type, label, source: "confirmed" as const, confidence };
    concepts.push(concept); return concept;
  };
  const product = add("product", business.category ?? business.name);
  const linkMany = (type: DemandConcept["type"], labels: string[], relationship: DemandConceptEdge["relationship"]) => labels.forEach((label) => { const concept = add(type, label); edges.push({ fromConceptId: concept.id, toConceptId: product.id, relationship, weight: .9 }); });
  linkMany("job", business.jobsToBeDone, "solves");
  linkMany("pain", business.painPoints, "causes");
  linkMany("desired_outcome", business.desiredOutcomes, "solves");
  linkMany("competitor", business.competitors, "competes_with");
  linkMany("substitute", business.substitutes, "substitutes_for");
  linkMany("switching_trigger", business.switchingTriggers, "triggers");
  ["looking for", "what do you use", "alternative", "too expensive", "need something simpler", "switching from"].forEach((label) => linkMany("buyer_phrase", [label], "expresses"));
  ["manually", "spreadsheet", "copy paste", "someone on the team", "built a script", "every week"].forEach((label) => linkMany("workaround", [label], "indicates"));
  return { concepts, edges };
}

export function generateSearchHypotheses(graph: DemandVocabularyGraph, directQuery?: string, budget = 6) {
  const products = graph.concepts.filter((c) => c.type === "product");
  const competitors = graph.concepts.filter((c) => c.type === "competitor");
  const pains = graph.concepts.filter((c) => c.type === "pain");
  const jobs = graph.concepts.filter((c) => c.type === "job");
  const workarounds = graph.concepts.filter((c) => c.type === "workaround");
  const hypotheses: Array<{ query: string; conceptId?: string; mode: "direct" | "exploitation" | "exploration" }> = [];
  if (directQuery?.trim()) hypotheses.push({ query: directQuery.trim(), mode: "direct" });
  for (const competitor of competitors.slice(0, 2)) hypotheses.push({ query: `"${competitor.label}" (alternative OR switching OR expensive OR cancelling)`, conceptId: competitor.id, mode: "exploitation" });
  for (const pain of pains.slice(0, 2)) hypotheses.push({ query: `"${pain.label}" (help OR solution OR frustrated OR need)`, conceptId: pain.id, mode: "exploitation" });
  if (products[0] && jobs[0]) hypotheses.push({ query: `"${jobs[0].label}" (how do you OR manually OR spreadsheet)`, conceptId: jobs[0].id, mode: "exploration" });
  if (workarounds[0] && products[0]) hypotheses.push({ query: `"${workarounds[0].label}" "${products[0].label}"`, conceptId: workarounds[0].id, mode: "exploration" });
  return hypotheses.filter((value, index, all) => all.findIndex((other) => other.query === value.query) === index).slice(0, budget);
}
