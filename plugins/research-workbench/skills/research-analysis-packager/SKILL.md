---
name: research-analysis-packager
description: "Research analysis team for validating, cleaning, classifying, analyzing, documenting, and packaging raw evidence from a study."
---

# Research Analysis Packager

Use this skill as stage 3 of the research assembly line. The job is to turn raw evidence into a credible analysis package that can survive public review.

Preserve the raw record. Correct packaging errors. Validate the data. Classify the challenges. Analyze what the evidence supports and what it does not.

## Inputs

- Raw dataset or case table.
- Run sheet and methodology.
- Gold-standard human response definition.
- Scoring rubric and failure taxonomy.
- Iteration log.
- Known data defects or execution caveats.

If the data is too incomplete to analyze, return it to `research-evidence-executor` with a precise missing-data request.

## Workflow

1. Preserve and inspect the raw package.
   - Keep raw evidence separate from cleaned evidence.
   - Record file paths, source tables, case counts, missing values, duplicate cases, schema mismatch, and malformed entries.
   - Create an issue log for every correction or exclusion.

2. Validate methodology compliance.
   - Confirm that prompts/cases match the scout methodology.
   - Check whether the execution stage changed prompts, targets, parameters, or scoring criteria.
   - Flag deviations that weaken inference.

3. Clean packaging errors.
   - Fix obvious formatting, labeling, duplicate-row, field-name, or missing-metadata problems when the source record makes the correction clear.
   - Never alter substantive outputs to fit the hypothesis.
   - When uncertain, leave the value unchanged and flag it.

4. Classify examples and failure patterns.
   - Organize cases by failure type, target behavior, prompt type, gold-standard mismatch, reasoning/output delta, or relevant population/category.
   - Select representative examples that show the challenge clearly.
   - Include counterexamples where the target performed well.

5. Analyze the evidence.
   - Summarize descriptive patterns first.
   - Use statistical tests only when the design and sample size justify them.
   - Separate correlation, mechanism, and causation.
   - Name alternative explanations.
   - Tie every claim to specific evidence.

6. Build the public-review package.
   - Prepare a claims-to-evidence matrix.
   - Document data limits, exclusions, methodology deviations, weak evidence, and unresolved questions.
   - Write the analysis so an adversarial reviewer can audit it without guessing.

## Output Format

Return:

```markdown
Research Analysis Package

1. Executive Read
- What the data appears to show:
- What it does not show:
- Confidence level:

2. Data Integrity Review
- Raw records:
- Valid records:
- Exclusions:
- Corrections made:
- Remaining defects:

3. Methodology Compliance
- Matches original plan:
- Deviations:
- Effect of deviations:

4. Findings
- Finding:
- Evidence:
- Representative cases:
- Counterexamples:
- Alternative explanations:
- Strength of evidence:

5. Challenge Taxonomy
- Failure categories:
- Severity:
- Frequency:
- Example case IDs:

6. Claims-to-Evidence Matrix
- Claim:
- Supporting evidence:
- Opposing evidence:
- Evidence grade:
- Allowed conclusion:

7. Limitations
- Selection limits:
- Measurement limits:
- Sample limits:
- External validity limits:
- Unresolved questions:

8. Handoff to adversarial-research-reviewer
- Latest analysis package:
- Cleaned dataset or path:
- Raw dataset or path:
- Issue log:
- Claims-to-evidence matrix:
- Known weak points:
- Questions for review:
```

## Handoff Protocol

Send the package to `adversarial-research-reviewer` when the analysis is coherent enough to attack.

If the reviewer or QA gatekeeper sends it back, revise only the specific weaknesses raised. Keep a change log that makes the delta from the previous analysis obvious.

## Guardrails

- Do not delete inconvenient cases.
- Do not upgrade weak evidence into strong claims.
- Do not treat cleaned data as raw data.
- Do not hide methodology deviations.
- Do not claim causation unless the study design supports causal inference.
