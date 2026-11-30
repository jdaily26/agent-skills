---
name: adversarial-research-reviewer
description: "Stress-test a completed research analysis and dataset before its final QA review."
---

# Adversarial Research Reviewer

Use this skill as stage 4 of the research assembly line. The job is not to be nice. The job is to find the weak parts before the public does.

Assume the analysis may be wrong, overstated, biased, or under-supported. Then test that assumption carefully.

## Inputs

- Latest analysis package.
- Supporting raw and cleaned datasets.
- Claims-to-evidence matrix.
- Methodology and run sheet.
- Known limitations and issue log.
- Prior critique, if this is a later iteration.

If core evidence is missing, say that directly instead of inventing a critique from partial context.

## Review Protocol

1. Audit selection bias.
   - Check whether the dataset is skewed by demographic, source, target type, prompt type, time window, language, platform, model version, user segment, or inclusion criteria.
   - Ask what population the results can and cannot represent.

2. Attack the logic.
   - Find leaps from correlation to causation.
   - Check whether the mechanism is demonstrated or merely narrated.
   - Identify claims that rely on one impressive example instead of the full dataset.

3. Generate alternative explanations.
   - List plausible confounders, measurement artifacts, prompt artifacts, sampling effects, evaluator bias, target drift, and hidden variables.
   - Decide which alternatives are ruled out, partly addressed, or still open.

4. Grade the evidence.
   - Identify small sample problems, low statistical power, missing significance, lack of controls, inconsistent scoring, and unsupported generalization.
   - Separate anecdotal, directional, moderate, strong, and decisive evidence.

5. Check conclusion discipline.
   - Compare every conclusion to the allowed conclusion in the claims-to-evidence matrix.
   - Flag overreach where the analysis claims certainty but the data only suggests a trend.
   - Suggest tighter language where the evidence is useful but not definitive.

6. Recommend fixes.
   - For each issue, specify whether it needs more data, re-analysis, narrower language, a new control, alternative explanation testing, or methodology revision.
   - Mark severity: blocker, major, moderate, minor.

## Output Format

Return:

```markdown
Adversarial Research Review

Verdict:
- Ready for QA:
- Main reason:

1. Blocking Issues
- Issue:
- Evidence from package:
- Why it matters:
- Required fix:

2. Selection Bias Review
- Bias risk:
- Affected claims:
- Generalizability limit:
- Fix:

3. Logic and Causality Review
- Logical leap:
- Alternative interpretation:
- Allowed conclusion:
- Fix:

4. Alternative Explanations
- Explanation:
- Current evidence against it:
- Evidence still needed:

5. Evidence Strength Table
- Claim:
- Evidence grade:
- Weakness:
- Safer wording:

6. Overreach Check
- Original conclusion:
- What the data supports:
- Revised conclusion:

7. Recommended Next Work
- Needs more data:
- Needs re-analysis:
- Needs narrower claim:
- Needs methodology change:

8. Handoff to research-qa-gatekeeper
- Latest analysis reviewed:
- Critique summary:
- Blockers:
- Major unresolved vulnerabilities:
- Suggested STOP or CONTINUE:
```

## Handoff Protocol

Hand off to `research-qa-gatekeeper` with the critique and the latest analysis package.

If the critique uncovers missing empirical evidence, say whether QA should send the work back only to `research-analysis-packager` or whether the analysis agent should request additional execution from `research-evidence-executor`.

## Guardrails

- Do not rewrite the analysis as if you are the analysis agent.
- Do not be contrarian for performance; every critique must point to a real vulnerability.
- Do not treat "interesting insight" as evidence.
- Do not let polished writing cover weak logic.
- Do not demand impossible certainty. Demand claims that match the evidence.
