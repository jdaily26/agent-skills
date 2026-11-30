import { evaluationDataset, businessForIndustry } from "./dataset.js";
import { classifyDeterministically } from "../src/domain/scoring.js";

let stateCorrect = 0; let scoreInRange = 0; let actionCorrect = 0; let falsePositives = 0;
const failures: Array<Record<string, unknown>> = [];
for (const example of evaluationDataset) {
  const result = classifyDeterministically({ source: "demo", sourceId: example.id, canonicalUrl: `https://example.com/${example.id}`, title: example.title, body: example.body, publishedAt: new Date(Date.now() - example.ageHours * 3_600_000).toISOString() }, businessForIndustry(example.industry));
  const stateOk = result.demandState === example.expectedState; const scoreOk = result.scores.demandScore >= example.minScore && result.scores.demandScore <= example.maxScore; const actionOk = result.recommendedAction === example.expectedAction;
  stateCorrect += Number(stateOk); scoreInRange += Number(scoreOk); actionCorrect += Number(actionOk);
  if (example.maxScore <= 55 && result.scores.demandScore >= 70) falsePositives += 1;
  if (!stateOk || !scoreOk || !actionOk) failures.push({ id: example.id, expected: { state: example.expectedState, score: [example.minScore, example.maxScore], action: example.expectedAction }, actual: { state: result.demandState, score: result.scores.demandScore, action: result.recommendedAction } });
}
const total = evaluationDataset.length;
console.log(JSON.stringify({ datasetVersion: "commercial-demand-v1", scoringModelVersion: "demand-score-v2", examples: total, metrics: { stateAccuracy: stateCorrect / total, scoreRangeAccuracy: scoreInRange / total, actionAccuracy: actionCorrect / total, falsePositiveRate: falsePositives / total }, failures: failures.slice(0, 20), deterministicCostUsd: 0 }, null, 2));
if (total < 100 || scoreInRange / total < .7 || falsePositives / total > .05) process.exitCode = 1;
