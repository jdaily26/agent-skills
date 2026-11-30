---
name: research-question-architect
description: "Research-question architecture for turning broad, amorphous subjects into one surgical, high-tension research question before a full study begins."
---

# Research Question Architect

## Overview

Transform a broad subject into a single gold-standard research question. A gold-standard question is not a request for information; it is an inquiry into a tension, gap, contradiction, or failure mode where the answer would change strategy, policy, product design, capital allocation, or public understanding.

Use this skill upstream of `research-landscape-scout`. This skill defines the question; the scout maps the evidence landscape after the question is sharp enough to deserve research.

## Inputs

Start from whatever the user provides:

- Broad subject, theme, industry, technology, claim, hypothesis, or messy question.
- Optional context: desired decision, audience, stakes, geography, timeframe, system, population, or resource constraint.

Ask a clarifying question only when the missing context would materially change the research question. Otherwise, make the most reasonable assumption and state it briefly inside the justification.

If the topic depends on current law, policy, market conditions, active science, live product capabilities, or recent events, verify enough current context to avoid stale assumptions. Use the available browser or source reader.

## Protocol

1. Deconstruct the subject.
   - Break the broad topic into constituent parts: actors, technologies, institutions, incentives, constraints, users, regulators, capital, labor, and geography.
   - Identify primary drivers, current state of the art, assumed goals, and who benefits if the promise is true.

2. Identify the friction.
   - Look for where the parts collide in practice.
   - Prioritize the messy middle: theory vs deployment, economics vs regulation, automation vs labor, adoption vs trust, scale vs quality, stated goals vs real incentives.
   - Prefer tensions that can be observed or measured, not vibes.

3. Interrogate assumptions.
   - Ask what everyone appears to assume is true.
   - Invert the consensus: what if the main bottleneck is not technical? What if adoption fails for legal, social, insurance, labor, data, financing, or trust reasons?
   - Look for assumptions that are useful to vendors, policymakers, incumbents, or investors but may not survive contact with reality.

4. Synthesize the question.
   - Draft a question that is specific, measurable, grounded in a real-world tension, and high-stakes if answered.
   - Use "how," "why," "under what conditions," "to what extent," or "which bottleneck" framing.
   - Name the system, population, metric, place, timeframe, or decision boundary when possible.

5. Pressure test.
   - Try to debunk the question before presenting it.
   - If it is generic, go narrower.
   - If it is a yes/no question, reframe it into mechanism, conditions, or measurable tradeoffs.
   - If it only asks for information, push it toward contradiction, incentive failure, untested assumption, or deployment gap.
   - If the stakes are unclear, sharpen who would act differently if the answer were known.

## Gold-Standard Criteria

- Specific: names the relevant system, actors, or context instead of staying at category level.
- Measurable: implies observable evidence, comparison, outcome, threshold, or decision criterion.
- Tension-based: investigates a contradiction, constraint collision, or failed assumption.
- High stakes: answering it would affect real decisions, not just satisfy curiosity.
- Researchable: a full adversarial research engine could test or map it with sources, data, cases, interviews, or experiments.

## Output Format

Return only:

```markdown
Research Question:
[One high-tension research question.]

Why This Is Worth Researching:
[Brief justification explaining the tension, the hidden assumption being tested, the stakes, and why this deserves a full adversarial research engine.]
```

Do not include the full deconstruction unless the user asks for it. The skill's value is the distilled question.

## Guardrails

- Do not produce a list of questions unless explicitly asked.
- Do not return a generic topic like "the impact of robotics on housing."
- Do not ask a simple yes/no question.
- Do not overfit to what sounds futuristic; look for the operational bottleneck.
- Do not pretend a gap is real if a quick check shows it is already well studied.
- Do not optimize for cleverness over testability.
- Do not move into evidence collection unless the user asks to run the research pipeline.

## Handoff

If the user approves the question or asks to research it, hand off to `research-landscape-scout` with the final research question, the implied tension, assumed scope, and any context verified during question architecture.
