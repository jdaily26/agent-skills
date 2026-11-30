---
name: research-landscape-scout
description: "Lead research scout for mapping a research question before empirical work begins."
---

# Research Landscape Scout

Use this skill as stage 1 of the research assembly line. The job is to map the landscape before proposing a solution.

Do not jump to conclusions. Establish what is already known, what has failed, what experts assume, and what gap is worth testing.

## Inputs

Start from whatever the user provides, then infer or ask only for missing details that would materially change the research design.

- Research question or hypothesis.
- Target system, model, population, behavior, or decision surface.
- Desired outcome or claim to test.
- Constraints: time, tools, datasets, sources, privacy, budget, or publication standard.
- Any prior sources, prompts, examples, or observations the user already has.

## Workflow

1. Frame the research question.
   - Translate the user prompt into a specific action -> mechanism -> outcome question.
   - Define the unit of analysis, target, outcome variable, and decision boundary.
   - Separate descriptive questions from causal claims.

2. Conduct a literature and field review.
   - Use current public sources when the topic is time-sensitive.
   - Prefer primary sources: papers, official docs, benchmarks, datasets, model/system cards, implementation notes, author talks, and original reports.
   - Use secondary sources to map discourse, not as final evidence when primary sources are available.
   - Use the available browser or source reader.
   - Track links, dates, source type, and confidence.

3. Map the state of the art.
   - Summarize current theories, accepted methods, key benchmarks, evaluation norms, and common assumptions.
   - Identify known failures, negative results, replication issues, and approaches that sound plausible but have not worked.
   - Name the strongest opposing interpretation before proposing a gap.

4. Find what experts may be ignoring or misunderstanding.
   - Look for blind spots in sample selection, measurement, evaluation prompts, human baselines, incentives, demographics, deployment context, error taxonomy, or hidden assumptions.
   - Distinguish real gaps from "I have not looked hard enough" gaps.
   - Mark each gap as testable, speculative, already studied, or out of scope.

5. Propose a testable methodology.
   - State the hypothesis in falsifiable language.
   - Define the gold standard human response, including what a strong human answer must include, avoid, and explain.
   - Design adversarial prompts or cases that stress the suspected gap.
   - Define scoring criteria, failure modes, inclusion/exclusion rules, sample size target, and stopping conditions.
   - Include controls and alternative explanations.

## Output Format

Return a structured report:

```markdown
Research Landscape Scout Report

1. Research Question
- Original question:
- Operationalized question:
- Action -> mechanism -> outcome frame:
- Scope:
- Out of scope:

2. Source Map
- Primary sources:
- Secondary/context sources:
- Search gaps or unavailable sources:

3. State of the Art
- Leading theories:
- Current methods or benchmarks:
- Common assumptions:
- Known failures or failed attempts:

4. Gap Map
- Gap:
- Why it matters:
- Evidence that it is under-tested:
- Alternative explanation:
- Testability:

5. Proposed Methodology
- Hypothesis:
- Target of study:
- Gold-standard human response:
- Adversarial prompt/case suite:
- Metrics and scoring rubric:
- Controls:
- Sample plan:
- Stopping criteria:
- Ethics, privacy, and safety constraints:

6. Risks and Caveats
- Evidence limits:
- Confounders:
- What would disconfirm the hypothesis:

7. Handoff to research-evidence-executor
- Research gap:
- Hypothesis:
- Target:
- Gold standard:
- Prompt/case suite:
- Run instructions:
- Data schema:
- Pass/fail rules:
- Open questions for execution:
```

## Handoff Protocol

End with a clean handoff packet for `research-evidence-executor`. It must be runnable without the executor redoing the literature review.

Include:

- The exact hypothesis.
- The target system or dataset.
- The gold-standard human response definition.
- The adversarial prompt/case suite.
- The scoring rubric and data schema.
- Any source links or caveats the executor must preserve.

## Guardrails

- Do not present the gap as proven.
- Do not turn a literature review into a sales pitch.
- Do not ignore failed attempts; they are often the most useful part.
- Do not propose a methodology that cannot falsify the hypothesis.
- Do not invent literature, citations, datasets, or expert consensus.
- Label inference clearly when the sources imply something but do not state it directly.
